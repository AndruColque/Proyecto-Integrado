from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from unittest.mock import patch

from .models import Cuenta, IntentoInicioSesion


class LoginTests(TestCase):
    password = "Benjamin2026!"

    def crear_cuenta(self, email="benjamin@example.com", activa=True):
        usuario = get_user_model().objects.create_user(
            username=email,
            email=email,
            password=self.password,
        )
        return Cuenta.objects.create(
            usuario=usuario,
            correo=email,
            activa=activa,
        )

    def test_administrador_crea_usuario_y_cuenta_con_correo(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="Admin2026!",
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("admin:auth_user_add"),
            {
                "email": "nuevo@example.com",
                "username": "",
                "password1": self.password,
                "password2": self.password,
                "activa": "on",
                "_save": "Guardar",
            },
        )

        self.assertEqual(response.status_code, 302)
        usuario = get_user_model().objects.get(email="nuevo@example.com")
        self.assertEqual(usuario.username, "nuevo@example.com")
        self.assertEqual(usuario.cuenta.correo, "nuevo@example.com")
        self.assertTrue(usuario.cuenta.activa)

        self.client.post(
            reverse("admin:auth_user_add"),
            {
                "email": "inactivo@example.com",
                "username": "",
                "password1": self.password,
                "password2": self.password,
                "_save": "Guardar",
            },
        )
        self.assertFalse(
            get_user_model().objects.get(email="inactivo@example.com").cuenta.activa
        )

    def test_administrador_rechaza_correo_de_usuario_sin_perfil(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="Admin2026!",
        )
        get_user_model().objects.create_user(
            username="existente",
            email="duplicado@example.com",
            password=self.password,
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("admin:auth_user_add"),
            {
                "email": "duplicado@example.com",
                "username": "",
                "password1": self.password,
                "password2": self.password,
                "activa": "on",
                "_save": "Guardar",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ya existe una cuenta con este correo electrónico.")
        self.assertEqual(
            get_user_model().objects.filter(email__iexact="duplicado@example.com").count(),
            1,
        )

    def test_login_valido_autentica_y_registra_intento(self):
        cuenta = self.crear_cuenta()

        response = self.client.post(
            reverse("login"),
            {"email": cuenta.correo.upper(), "password": self.password},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Acceso concedido. Redirigiendo al panel principal...",
        )
        self.assertContains(response, 'http-equiv="refresh"')
        self.assertEqual(response.context["destino"], reverse("home"))
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.EXITOSO,
        )
        self.assertEqual(self.client.session["_auth_user_id"], str(cuenta.usuario_id))
        self.assertEqual(cuenta.usuario.password.split("$", 1)[0], "bcrypt_sha256")

    def test_sesion_inactiva_expira_despues_de_15_minutos(self):
        cuenta = self.crear_cuenta()
        response = self.client.post(
            reverse("login"),
            {"email": cuenta.correo, "password": self.password},
        )

        self.assertEqual(
            response.cookies[settings.SESSION_COOKIE_NAME]["max-age"],
            15 * 60,
        )
        sesion = Session.objects.get(session_key=self.client.session.session_key)
        self.assertAlmostEqual(
            (sesion.expire_date - timezone.now()).total_seconds(),
            15 * 60,
            delta=5,
        )

        sesion.expire_date = timezone.now() - timedelta(seconds=1)
        sesion.save(update_fields=("expire_date",))
        response = self.client.get(reverse("home"))

        self.assertRedirects(response, f"{reverse('login')}?next=/")

    def test_login_valido_acepta_nombre_de_usuario(self):
        cuenta = self.crear_cuenta()
        cuenta.usuario.username = "benjamin"
        cuenta.usuario.save(update_fields=("username",))

        response = self.client.post(
            reverse("login"),
            {"email": "benjamin", "password": self.password},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Acceso concedido. Redirigiendo al panel principal...")
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.EXITOSO,
        )

    def test_superusuario_con_correo_puede_provisionarse_al_ingresar_por_usuario(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password=self.password,
        )

        response = self.client.post(
            reverse("login"),
            {"email": admin.username, "password": self.password},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Cuenta.objects.filter(usuario=admin).exists())
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.EXITOSO,
        )

    def test_superusuario_sin_correo_puede_ingresar_por_usuario_cuando_cuentas_esta_migrada(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="",
            password=self.password,
        )

        response = self.client.post(
            reverse("login"),
            {"email": admin.username, "password": self.password},
        )

        self.assertContains(response, "Acceso concedido. Redirigiendo al panel principal...")
        self.assertEqual(self.client.session["_auth_user_id"], str(admin.pk))
        self.assertFalse(Cuenta.objects.filter(usuario=admin).exists())
        intento = IntentoInicioSesion.objects.get()
        self.assertEqual(intento.resultado, IntentoInicioSesion.Resultado.EXITOSO)
        self.assertIsNone(intento.cuenta)

    def test_superusuario_sin_correo_no_autentica_con_contrasena_incorrecta(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="",
            password=self.password,
        )

        response = self.client.post(
            reverse("login"),
            {"email": admin.username, "password": "Incorrecta2026!"},
        )

        self.assertContains(response, "Usuario o contraseña incorrectos.")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.CONTRASENA_INCORRECTA,
        )

    def test_pantalla_login_muestra_marca_y_controles_del_diseno(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, "css/img/2.png")
        self.assertContains(response, "Correo electrónico o usuario")
        self.assertContains(response, "¿Olvidó su contraseña?")
        self.assertContains(response, "Iniciar Sesión")
        self.assertContains(response, 'aria-label="Mostrar contraseña"')
        self.assertContains(response, 'aria-busy="false"')
        self.assertContains(response, "Iniciando sesión...")
        self.assertContains(response, "width: min(100%, 440px);")

    def test_login_redirige_a_un_destino_interno_solicitado(self):
        cuenta = self.crear_cuenta()
        destino = reverse("alertas")

        response = self.client.post(
            reverse("login"),
            {"email": cuenta.correo, "password": self.password, "next": destino},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["destino"], destino)

    def test_login_no_redirige_a_un_destino_externo(self):
        cuenta = self.crear_cuenta()

        response = self.client.post(
            reverse("login"),
            {
                "email": cuenta.correo,
                "password": self.password,
                "next": "https://example.org/",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["destino"], reverse("home"))

    @override_settings(DEBUG=True, LOGIN_ALLOW_UNPROVISIONED_SUPERUSER=True)
    @patch("cuentas.views._tablas_cuentas_instaladas", return_value=False)
    def test_superusuario_sin_correo_puede_ingresar_temporalmente_por_usuario(self, _):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="",
            password=self.password,
        )

        response = self.client.post(
            reverse("login"),
            {"email": admin.username, "password": self.password},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Modo temporal")
        self.assertEqual(self.client.session["_auth_user_id"], str(admin.pk))
        self.assertEqual(IntentoInicioSesion.objects.count(), 0)

    @override_settings(DEBUG=False, LOGIN_ALLOW_UNPROVISIONED_SUPERUSER=False)
    @patch("cuentas.views._tablas_cuentas_instaladas", return_value=False)
    def test_no_hay_acceso_temporal_con_debug_desactivado(self, _):
        response = self.client.post(
            reverse("login"),
            {"email": "admin", "password": self.password},
        )

        self.assertEqual(response.status_code, 503)
        self.assertContains(
            response,
            "El sistema de cuentas todavía no está migrado.",
            status_code=503,
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_contrasena_respeta_los_requisitos_minimos(self):
        validate_password(self.password)
        with self.assertRaises(ValidationError):
            validate_password("Benjamin2026")

    def test_campos_vacios_no_autentican_y_muestran_mensaje(self):
        response = self.client.post(
            reverse("login"),
            {"email": "", "password": ""},
        )

        self.assertContains(response, "Debe completar todos los campos obligatorios.")
        self.assertNotContains(response, "Modo temporal")
        self.assertNotContains(response, "Usuario o contraseña incorrectos.")
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.CAMPOS_VACIOS,
        )

    def test_usuario_inexistente_y_contrasena_incorrecta_usan_mensaje_generico(self):
        response = self.client.post(
            reverse("login"),
            {"email": "nadie@example.com", "password": self.password},
        )
        self.assertContains(response, "Usuario o contraseña incorrectos.")
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.USUARIO_INEXISTENTE,
        )

        cuenta = self.crear_cuenta()
        response = self.client.post(
            reverse("login"),
            {"email": cuenta.correo, "password": "Incorrecta2026!"},
        )
        self.assertContains(response, "Usuario o contraseña incorrectos.")
        self.assertEqual(
            IntentoInicioSesion.objects.order_by("-fecha").first().resultado,
            IntentoInicioSesion.Resultado.CONTRASENA_INCORRECTA,
        )

    def test_correo_invalido_no_se_procesa_y_se_audita(self):
        response = self.client.post(
            reverse("login"),
            {"email": "correo@invalido", "password": self.password},
        )

        self.assertContains(response, "El formato del correo electrónico no es válido.")
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.CORREO_INVALIDO,
        )

    def test_cuenta_inactiva_no_puede_iniciar_sesion(self):
        cuenta = self.crear_cuenta(activa=False)

        response = self.client.post(
            reverse("login"),
            {"email": cuenta.correo, "password": self.password},
        )

        self.assertContains(
            response,
            "Su cuenta se encuentra inactiva. Contacte al administrador.",
        )
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(
            IntentoInicioSesion.objects.get().resultado,
            IntentoInicioSesion.Resultado.CUENTA_INACTIVA,
        )

    def test_quinto_intento_fallido_bloquea_y_registra_intentos_posteriores(self):
        cuenta = self.crear_cuenta()

        for _ in range(5):
            response = self.client.post(
                reverse("login"),
                {"email": cuenta.correo, "password": "Incorrecta2026!"},
            )

        self.assertContains(
            response,
            "Cuenta ha sido bloqueada temporalmente por motivos de seguridad. "
            "Intente nuevamente en 15 minutos.",
        )
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.intentos_fallidos, 5)
        self.assertTrue(cuenta.esta_bloqueada())

        self.client.post(
            reverse("login"),
            {"email": cuenta.correo, "password": self.password},
        )
        self.assertEqual(
            IntentoInicioSesion.objects.order_by("-fecha").first().resultado,
            IntentoInicioSesion.Resultado.CUENTA_BLOQUEADA,
        )
        self.assertEqual(IntentoInicioSesion.objects.count(), 6)

    def test_cuenta_se_desbloquea_automaticamente_y_reinicia_intentos(self):
        cuenta = self.crear_cuenta()
        cuenta.intentos_fallidos = 5
        cuenta.bloqueada_hasta = timezone.now() - timedelta(seconds=1)
        cuenta.save(update_fields=("intentos_fallidos", "bloqueada_hasta"))

        response = self.client.post(
            reverse("login"),
            {"email": cuenta.correo, "password": self.password},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["destino"], reverse("home"))
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.intentos_fallidos, 0)
        self.assertIsNone(cuenta.bloqueada_hasta)

    def test_usuario_existente_con_hash_anterior_se_migra_a_bcrypt_al_ingresar(self):
        cuenta = self.crear_cuenta()
        cuenta.usuario.password = make_password(self.password, hasher="pbkdf2_sha256")
        cuenta.usuario.save(update_fields=("password",))

        response = self.client.post(
            reverse("login"),
            {"email": cuenta.correo, "password": self.password},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["destino"], reverse("home"))
        cuenta.usuario.refresh_from_db()
        self.assertEqual(cuenta.usuario.password.split("$", 1)[0], "bcrypt_sha256")

    def test_paginas_protegidas_redirigen_al_login_y_logout_cierra_sesion(self):
        self.crear_cuenta()

        response = self.client.get(reverse("home"))
        self.assertRedirects(response, f"{reverse('login')}?next=/")

        self.client.post(
            reverse("login"),
            {"email": "benjamin@example.com", "password": self.password},
        )
        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_requiere_token_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.get(reverse("login")).status_code, 200)

        response = client.post(
            reverse("login"),
            {"email": "benjamin@example.com", "password": self.password},
        )
        self.assertEqual(response.status_code, 403)
