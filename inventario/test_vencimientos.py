from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Cuenta
from .models import Categoria, Lote, Producto, UnidadMedida
from .servicios_vencimientos import clasificar_vencimiento


class VencimientoTests(SimpleTestCase):

    def setUp(self):
        self.hoy = date(2026, 11, 25)

    def test_lote_vencido(self):
        resultado = clasificar_vencimiento(
            self.hoy - timedelta(days=1),
            self.hoy,
        )
        self.assertEqual(resultado["estado"], "Vencido")

    def test_vence_hoy(self):
        resultado = clasificar_vencimiento(
            self.hoy,
            self.hoy,
        )
        self.assertEqual(resultado["estado"], "Vence hoy")

    def test_por_vencer_dentro_de_3_meses(self):
        resultado = clasificar_vencimiento(
            self.hoy + timedelta(days=30),
            self.hoy,
        )
        self.assertEqual(
            resultado["estado"],
            "Por vencer · dentro de 3 meses",
        )

    def test_limite_3_meses(self):
        resultado = clasificar_vencimiento(
            self.hoy + timedelta(days=90),
            self.hoy,
        )
        self.assertEqual(
            resultado["estado"],
            "Por vencer · dentro de 3 meses",
        )

    def test_por_vencer_entre_3_y_5_meses(self):
        resultado = clasificar_vencimiento(
            self.hoy + timedelta(days=120),
            self.hoy,
        )
        self.assertEqual(
            resultado["estado"],
            "Por vencer · entre 3 y 5 meses",
        )

    def test_vigente_despues_de_5_meses(self):
        resultado = clasificar_vencimiento(
            self.hoy + timedelta(days=180),
            self.hoy,
        )
        self.assertEqual(
            resultado["estado"],
            "Vigente · después de 5 meses",
        )

    def test_sin_fecha(self):
        resultado = clasificar_vencimiento(
            None,
            self.hoy,
        )
        self.assertEqual(
            resultado["estado"],
            "Sin fecha de vencimiento",
        )


class AlertasViewTests(TestCase):

    def setUp(self):
        email = "prueba@example.com"
        usuario = get_user_model().objects.create_user(
            username=email,
            email=email,
        )
        Cuenta.objects.create(
            usuario=usuario,
            correo=email,
            correo_verificado=True,
        )
        self.client.force_login(usuario)

        categoria = Categoria.objects.create(nombre="Cuidado")
        unidad = UnidadMedida.objects.create(
            nombre="Unidad",
            simbolo="ud",
        )
        producto = Producto.objects.create(
            codigo="ALT-001",
            nombre="Producto de prueba",
            categoria=categoria,
            unidad_medida=unidad,
            stock=2,
        )
        hoy = timezone.localdate()
        Lote.objects.create(
            producto=producto,
            identificador="ALT-VENCIDO",
            existencias=1,
            fecha_vencimiento=hoy - timedelta(days=1),
        )
        Lote.objects.create(
            producto=producto,
            identificador="ALT-3M",
            existencias=1,
            fecha_vencimiento=hoy + timedelta(days=30),
        )
        Lote.objects.create(
            producto=producto,
            identificador="ALT-5M",
            existencias=1,
            fecha_vencimiento=hoy + timedelta(days=120),
        )
        Lote.objects.create(
            producto=producto,
            identificador="ALT-VIGENTE",
            existencias=1,
            fecha_vencimiento=hoy + timedelta(days=180),
        )

    def test_pantalla_muestra_lotes_en_alerta_y_excluye_vigentes_lejanos(self):
        response = self.client.get(reverse("alertas"))

        self.assertEqual(response.status_code, 200)
        lotes = response.context["lotes"]
        identificadores = [lote.identificador for lote in lotes]
        self.assertIn("ALT-VENCIDO", identificadores)
        self.assertIn("ALT-3M", identificadores)
        self.assertIn("ALT-5M", identificadores)
        self.assertNotIn("ALT-VIGENTE", identificadores)