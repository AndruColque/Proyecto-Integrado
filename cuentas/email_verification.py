import logging
from smtplib import SMTPException

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ImproperlyConfigured, SuspiciousOperation
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .tokens import email_verification_token_generator

logger = logging.getLogger(__name__)


def programar_verificacion_correo(request, cuenta):
    def enviar_correo():
        uidb64 = urlsafe_base64_encode(force_bytes(cuenta.usuario_id))
        token = email_verification_token_generator.make_token(cuenta.usuario)
        try:
            enlace = request.build_absolute_uri(
                reverse(
                    "verify_email",
                    kwargs={"uidb64": uidb64, "token": token},
                )
            )
            enviados = send_mail(
                "Verifica tu correo electrónico",
                (
                    "Para confirmar que tienes acceso a esta dirección, abre este enlace:\n\n"
                    f"{enlace}\n\n"
                    "El enlace caduca 15 minutos después de generarse. Si no solicitaste "
                    "esta verificación, ignora este mensaje."
                ),
                settings.DEFAULT_FROM_EMAIL,
                [cuenta.correo],
                fail_silently=False,
            )
        except (
            ImproperlyConfigured,
            OSError,
            SMTPException,
            SuspiciousOperation,
        ):
            logger.exception(
                "No se pudo enviar la verificación para la cuenta %s.",
                cuenta.pk,
            )
            messages.error(
                request,
                "No se pudo enviar el correo de verificación. "
                "Revisa la configuración del servicio de correo.",
            )
            return

        if enviados != 1:
            logger.error(
                "El backend de correo no envió la verificación de la cuenta %s.",
                cuenta.pk,
            )
            messages.error(
                request,
                "El servicio de correo no confirmó el envío del enlace de verificación.",
            )

    transaction.on_commit(enviar_correo)
