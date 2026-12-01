from math import ceil

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    get_user_model,
    login as auth_login,
    logout as auth_logout,
)
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator
from django.db import connection, transaction
from django.db.models import Q
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.encoding import force_str
from django.utils import timezone
from django.utils.http import (
    urlsafe_base64_decode,
)
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from .forms import LoginForm
from .models import Cuenta, IntentoInicioSesion
from .tokens import email_verification_token_generator


MENSAJE_CREDENCIALES_INVALIDAS = "Usuario o contraseña incorrectos."
MENSAJE_CORREO_INVALIDO = "El formato del correo electrónico no es válido."
MENSAJE_CUENTA_INACTIVA = "Su cuenta se encuentra inactiva. Contacte al administrador."
INTENTOS_MAXIMOS = 5


def _tablas_cuentas_instaladas():
    tablas = connection.introspection.table_names()
    return (
        Cuenta._meta.db_table in tablas
        and IntentoInicioSesion._meta.db_table in tablas
    )


def _registrar_intento(identificador, resultado, cuenta=None):
    IntentoInicioSesion.objects.create(
        correo_ingresado=identificador[:254],
        resultado=resultado,
        cuenta=cuenta,
    )


def _obtener_cuenta_superusuario(usuario):
    cuenta = (
        Cuenta.objects.select_for_update()
        .select_related("usuario")
        .filter(usuario=usuario)
        .first()
    )
    if cuenta is not None:
        return cuenta

    correo = usuario.email.strip().lower()
    if not correo:
        return None
    try:
        EmailValidator()(correo)
    except ValidationError:
        return None
    if Cuenta.objects.filter(correo__iexact=correo).exists():
        return None

    Cuenta.objects.get_or_create(
        usuario=usuario,
        defaults={"correo": correo, "correo_verificado": True},
    )
    return (
        Cuenta.objects.select_for_update()
        .select_related("usuario")
        .filter(usuario=usuario)
        .first()
    )


def _mostrar_acceso_concedido(request, usuario):
    auth_login(request, usuario)
    messages.success(
        request,
        "Acceso concedido. Redirigiendo al panel principal...",
    )
    return render(
        request,
        "login.html",
        {
            "form": LoginForm(),
            "next": "",
            "acceso_concedido": True,
            "destino": reverse("home"),
        },
    )


@login_not_required
def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method != "POST":
        return render(
            request,
            "login.html",
            {
                "form": LoginForm(),
                "next": request.GET.get("next", ""),
            },
        )

    correo_ingresado = request.POST.get("email", "").strip()
    contrasena = request.POST.get("password", "")
    form = LoginForm(request.POST)
    tablas_instaladas = _tablas_cuentas_instaladas()
    contexto = {
        "form": form,
        "next": request.POST.get("next", request.GET.get("next", "")),
    }

    if not correo_ingresado or not contrasena:
        list(messages.get_messages(request))
        if tablas_instaladas:
            _registrar_intento(
                correo_ingresado,
                IntentoInicioSesion.Resultado.CAMPOS_VACIOS,
            )
        messages.warning(request, "Debe completar todos los campos obligatorios.")
        return render(request, "login.html", contexto)

    modo_superusuario_temporal = (
        settings.DEBUG
        and settings.LOGIN_ALLOW_UNPROVISIONED_SUPERUSER
        and not tablas_instaladas
    )
    if not tablas_instaladas and not modo_superusuario_temporal:
        messages.error(
            request,
            "El sistema de cuentas todavía no está migrado. "
            "Ejecuta las migraciones antes de iniciar sesión.",
        )
        return render(request, "login.html", contexto, status=503)

    if not form.is_valid():
        if not modo_superusuario_temporal:
            _registrar_intento(
                correo_ingresado,
                IntentoInicioSesion.Resultado.CORREO_INVALIDO,
            )
        messages.error(request, MENSAJE_CORREO_INVALIDO)
        return render(request, "login.html", contexto)

    if modo_superusuario_temporal:
        messages.warning(
            request,
            "Modo temporal: la auditoría y el bloqueo se activarán al migrar la app cuentas.",
        )
        identificador = form.cleaned_data["email"].strip()
        usuario = next(
            (
                candidato
                for candidato in get_user_model().objects.filter(
                    Q(email__iexact=identificador)
                    | Q(username__iexact=identificador),
                    is_superuser=True,
                )
                if candidato.is_active and candidato.check_password(contrasena)
            ),
            None,
        )
        if usuario is None:
            messages.error(request, MENSAJE_CREDENCIALES_INVALIDAS)
            return render(request, "login.html", contexto)
        if usuario._password is not None:
            usuario.save(update_fields=("password",))
        return _mostrar_acceso_concedido(request, usuario)

    identificador = form.cleaned_data["email"].strip()
    try:
        EmailValidator()(identificador)
    except ValidationError:
        correo = None
    else:
        correo = identificador.lower()

    cuenta = None
    resultado = None
    usuario = None
    ahora = timezone.now()
    usuario_por_nombre = None

    with transaction.atomic():
        if correo is not None:
            cuenta = (
                Cuenta.objects.select_for_update()
                .select_related("usuario")
                .filter(correo=correo)
                .first()
            )

        if cuenta is None and correo is not None:
            usuario_superadmin = (
                get_user_model()
                .objects.filter(email__iexact=correo, is_superuser=True)
                .first()
            )
            if usuario_superadmin is not None:
                cuenta = _obtener_cuenta_superusuario(usuario_superadmin)

        if cuenta is None:
            usuario_por_nombre = get_user_model().objects.filter(
                username=identificador
            ).first()
            if usuario_por_nombre is not None:
                cuenta = (
                    Cuenta.objects.select_for_update()
                    .select_related("usuario")
                    .filter(usuario=usuario_por_nombre)
                    .first()
                )
                if cuenta is None and usuario_por_nombre.is_superuser:
                    cuenta = _obtener_cuenta_superusuario(usuario_por_nombre)

        if (
            cuenta is None
            and usuario_por_nombre is not None
            and usuario_por_nombre.is_superuser
            and not usuario_por_nombre.email.strip()
        ):
            if not usuario_por_nombre.is_active:
                resultado = IntentoInicioSesion.Resultado.CUENTA_INACTIVA
            elif usuario_por_nombre.check_password(contrasena):
                usuario = usuario_por_nombre
                if usuario._password is not None:
                    usuario.save(update_fields=("password",))
                resultado = IntentoInicioSesion.Resultado.EXITOSO
            else:
                resultado = IntentoInicioSesion.Resultado.CONTRASENA_INCORRECTA
        elif cuenta is None:
            if correo is None and "@" in identificador:
                resultado = IntentoInicioSesion.Resultado.CORREO_INVALIDO
            else:
                resultado = IntentoInicioSesion.Resultado.USUARIO_INEXISTENTE
        else:
            if cuenta.bloqueada_hasta is not None and not cuenta.esta_bloqueada(ahora):
                cuenta.intentos_fallidos = 0
                cuenta.bloqueada_hasta = None
            if cuenta.esta_bloqueada(ahora):
                resultado = IntentoInicioSesion.Resultado.CUENTA_BLOQUEADA
            elif not cuenta.activa or not cuenta.usuario.is_active:
                resultado = IntentoInicioSesion.Resultado.CUENTA_INACTIVA
            elif not cuenta.usuario.check_password(contrasena):
                cuenta.intentos_fallidos += 1
                if cuenta.intentos_fallidos >= INTENTOS_MAXIMOS:
                    cuenta.bloquear_temporalmente(ahora)
                    resultado = IntentoInicioSesion.Resultado.CUENTA_BLOQUEADA
                else:
                    resultado = IntentoInicioSesion.Resultado.CONTRASENA_INCORRECTA
                cuenta.save(update_fields=("intentos_fallidos", "bloqueada_hasta"))
            elif not cuenta.correo_verificado:
                cuenta.intentos_fallidos = 0
                cuenta.bloqueada_hasta = None
                cuenta.save(update_fields=("intentos_fallidos", "bloqueada_hasta"))
                resultado = IntentoInicioSesion.Resultado.CORREO_NO_VERIFICADO
            else:
                usuario = cuenta.usuario
                cuenta.intentos_fallidos = 0
                cuenta.bloqueada_hasta = None
                cuenta.save(update_fields=("intentos_fallidos", "bloqueada_hasta"))
                if usuario._password is not None:
                    usuario.save(update_fields=("password",))
                resultado = IntentoInicioSesion.Resultado.EXITOSO

        _registrar_intento(correo_ingresado, resultado, cuenta)

    if usuario is None:
        if resultado == IntentoInicioSesion.Resultado.CORREO_INVALIDO:
            messages.error(request, MENSAJE_CORREO_INVALIDO)
        elif resultado == IntentoInicioSesion.Resultado.CUENTA_BLOQUEADA:
            minutos_restantes = max(
                1,
                ceil((cuenta.bloqueada_hasta - timezone.now()).total_seconds() / 60),
            )
            unidad_tiempo = "minuto" if minutos_restantes == 1 else "minutos"
            messages.warning(
                request,
                "Cuenta ha sido bloqueada temporalmente por motivos de seguridad. "
                f"Intente nuevamente en {minutos_restantes} {unidad_tiempo}.",
            )
        elif resultado == IntentoInicioSesion.Resultado.CUENTA_INACTIVA:
            messages.error(request, MENSAJE_CUENTA_INACTIVA)
        elif resultado == IntentoInicioSesion.Resultado.CORREO_NO_VERIFICADO:
            messages.error(
                request,
                "Confirma la propiedad de tu correo electrónico desde el enlace enviado "
                "antes de iniciar sesión.",
            )
        else:
            messages.error(request, MENSAJE_CREDENCIALES_INVALIDAS)
        return render(request, "login.html", contexto)

    return _mostrar_acceso_concedido(request, usuario)


@never_cache
@login_not_required
@require_http_methods(["GET", "POST"])
def verify_email_view(request, uidb64, token):
    user_model = get_user_model()
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        usuario = user_model._default_manager.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, user_model.DoesNotExist):
        usuario = None

    if usuario is None or not email_verification_token_generator.check_token(
        usuario,
        token,
    ):
        return render(
            request,
            "cuentas/verify_email.html",
            {"estado": "invalido"},
            status=400,
        )

    cuenta = Cuenta.objects.filter(usuario=usuario).first()
    if cuenta is None:
        return render(
            request,
            "cuentas/verify_email.html",
            {"estado": "invalido"},
            status=400,
        )

    if cuenta.correo_verificado:
        estado = "ya_verificado"
    elif request.method == "POST":
        cuenta.correo_verificado = True
        cuenta.save(update_fields=("correo_verificado",))
        estado = "verificado"
    else:
        estado = "confirmar"

    return render(
        request,
        "cuentas/verify_email.html",
        {"estado": estado},
    )


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect("login")

