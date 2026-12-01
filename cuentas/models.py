from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import Group
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class Cuenta(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cuenta",
    )
    correo = models.EmailField(max_length=254)
    correo_verificado = models.BooleanField(default=False)
    activa = models.BooleanField(default=True)
    intentos_fallidos = models.PositiveSmallIntegerField(default=0)
    bloqueada_hasta = models.DateTimeField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("correo"), name="cuentas_correo_unico_ci"),
        ]
        verbose_name = "cuenta"
        verbose_name_plural = "cuentas"

    def save(self, *args, **kwargs):
        self.correo = self.correo.strip().lower()
        super().save(*args, **kwargs)

    def esta_bloqueada(self, ahora=None):
        ahora = ahora or timezone.now()
        return self.bloqueada_hasta is not None and self.bloqueada_hasta > ahora

    def bloquear_temporalmente(self, ahora=None):
        ahora = ahora or timezone.now()
        self.bloqueada_hasta = ahora + timedelta(minutes=15)

    def __str__(self):
        return self.correo


class IntentoInicioSesion(models.Model):
    class Resultado(models.TextChoices):
        EXITOSO = "exitoso", "Exitoso"
        CONTRASENA_INCORRECTA = "contrasena_incorrecta", "Contraseña incorrecta"
        USUARIO_INEXISTENTE = "usuario_inexistente", "Usuario inexistente"
        CUENTA_BLOQUEADA = "cuenta_bloqueada", "Cuenta bloqueada"
        CUENTA_INACTIVA = "cuenta_inactiva", "Cuenta inactiva"
        CORREO_NO_VERIFICADO = "correo_no_verificado", "Correo no verificado"
        CORREO_INVALIDO = "correo_invalido", "Correo inválido"
        CAMPOS_VACIOS = "campos_vacios", "Campos vacíos"

    correo_ingresado = models.CharField(max_length=254, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)
    resultado = models.CharField(max_length=32, choices=Resultado.choices)
    cuenta = models.ForeignKey(
        Cuenta,
        on_delete=models.SET_NULL,
        related_name="intentos_inicio_sesion",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "intento de inicio de sesión"
        verbose_name_plural = "intentos de inicio de sesión"

    def __str__(self):
        return f"{self.correo_ingresado}: {self.get_resultado_display()} ({self.fecha})"


class RolSistema(models.Model):
    grupo = models.OneToOneField(
        Group,
        on_delete=models.CASCADE,
        related_name="rol_sistema",
    )
    codigo = models.CharField(max_length=30, unique=True)
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)
    protegido = models.BooleanField(default=False)
    personalizable = models.BooleanField(default=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ("nombre",)
        verbose_name = "rol del sistema"
        verbose_name_plural = "roles del sistema"

    def __str__(self):
        return f"{self.nombre} ({self.codigo})"
