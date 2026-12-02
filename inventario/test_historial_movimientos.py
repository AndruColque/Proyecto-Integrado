from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Cuenta

from .models import Categoria, Entrada, Lote, Producto, Salida, UnidadMedida


class HistorialMovimientosTests(TestCase):
    def setUp(self):
        usuario = get_user_model()
        self.administrador = usuario.objects.create_user(
            username="admin-inventario",
            email="admin-inventario@example.com",
            password="test-password",
            is_staff=True,
            is_superuser=True,
        )
        Cuenta.objects.create(
            usuario=self.administrador,
            correo=self.administrador.email,
            correo_verificado=True,
        )
        self.otro_usuario = usuario.objects.create_user(
            username="otro-usuario",
            password="test-password",
        )
        categoria = Categoria.objects.create(nombre="Cuidado")
        unidad = UnidadMedida.objects.create(nombre="Unidad", simbolo="ud")
        self.producto = Producto.objects.create(
            codigo="HIST-001",
            nombre="Producto historial",
            categoria=categoria,
            unidad_medida=unidad,
        )
        self.lote = Lote.objects.create(
            producto=self.producto,
            identificador="HIST-LOTE-001",
            existencias=20,
        )
        self.client.force_login(self.administrador)

    def test_historial_combina_movimientos_en_orden_cronologico(self):
        entrada = Entrada.objects.create(
            producto=self.producto,
            lote=self.lote,
            cantidad=2,
            motivo=Entrada.Motivo.COMPRA,
            responsable=self.administrador,
        )
        salida = Salida.objects.create(
            producto=self.producto,
            lote=self.lote,
            cantidad=1,
            motivo=Salida.Motivo.MERMA,
            responsable=self.administrador,
            observaciones="Producto dañado",
        )
        ahora = timezone.now()
        Entrada.objects.filter(pk=entrada.pk).update(fecha=ahora - timedelta(days=1))
        Salida.objects.filter(pk=salida.pk).update(fecha=ahora)

        response = self.client.get(reverse("historial_movimientos"))

        self.assertEqual(response.status_code, 200)
        movimientos = list(response.context["page_obj"].object_list)
        self.assertEqual([movimiento["tipo"] for movimiento in movimientos], ["Salida", "Entrada"])
        self.assertEqual(movimientos[0]["responsable_texto"], self.administrador.username)
        self.assertEqual(movimientos[0]["categoria_texto"], "Cuidado")
        self.assertEqual(movimientos[0]["motivo_texto"], "Merma")
        self.assertEqual(movimientos[0]["observaciones_texto"], "Producto dañado")

    def test_filtros_paginacion_y_exportacion_csv(self):
        for cantidad in range(26):
            Entrada.objects.create(
                producto=self.producto,
                lote=self.lote,
                cantidad=1,
                motivo=Entrada.Motivo.COMPRA,
                responsable=self.administrador,
            )
        Salida.objects.create(
            producto=self.producto,
            lote=self.lote,
            cantidad=1,
            motivo=Salida.Motivo.VENTA,
            responsable=self.administrador,
        )

        filtros = {
            "tipo": "salida",
            "producto": str(self.producto.pk),
            "categoria": str(self.producto.categoria.pk),
            "lote": str(self.lote.pk),
            "fecha_desde": timezone.localdate().isoformat(),
            "fecha_hasta": timezone.localdate().isoformat(),
        }
        response = self.client.get(reverse("historial_movimientos"), filtros)

        self.assertEqual(response.context["total_movimientos"], 1)
        self.assertEqual(len(response.context["page_obj"]), 1)
        self.assertEqual(response.context["page_obj"][0]["tipo"], "Salida")

        pagina_dos = self.client.get(reverse("historial_movimientos"), {"page": 2})
        self.assertEqual(pagina_dos.context["total_movimientos"], 27)
        self.assertEqual(pagina_dos.context["page_obj"].number, 2)
        self.assertEqual(len(pagina_dos.context["page_obj"]), 2)

        exportacion = self.client.get(reverse("exportar_historial_movimientos"), filtros)
        contenido_bytes = b"".join(exportacion.streaming_content)
        contenido = contenido_bytes.decode("utf-8-sig")
        self.assertEqual(exportacion.status_code, 200)
        self.assertTrue(contenido_bytes.startswith(b"\xef\xbb\xbf"))
        self.assertIn("Tipo de movimiento;Fecha/Hora", contenido)
        self.assertIn("\r\n", contenido)
        self.assertIn("Usuario Responsable", contenido)
        self.assertIn("Categoría", contenido)
        self.assertIn("Motivo", contenido)
        self.assertIn("Venta", contenido)
        self.assertIn("Observaciones", contenido)
        self.assertIn("Salida", contenido)
        self.assertNotIn("Entrada", contenido)

    def test_movimientos_registrados_usan_el_usuario_de_sesion(self):
        url = reverse("movimientos")
        datos = {
            "tipo": "entrada",
            "submission_key": uuid4(),
            "producto": self.producto.pk,
            "lote": self.lote.pk,
            "cantidad": 2,
            "motivo": Entrada.Motivo.COMPRA,
            "responsable": self.otro_usuario.pk,
        }
        response = self.client.post(url, datos)
        self.assertRedirects(response, url)
        entrada = Entrada.objects.get()
        self.assertEqual(entrada.responsable, self.administrador)

        datos.update(
            tipo="salida",
            cantidad=1,
            motivo=Salida.Motivo.VENTA,
            submission_key=uuid4(),
        )
        response = self.client.post(url, datos)
        self.assertRedirects(response, url)
        salida = Salida.objects.get()
        self.assertEqual(salida.responsable, self.administrador)

    def test_historial_requiere_sesion_de_administrador(self):
        self.client.logout()

        response = self.client.get(reverse("historial_movimientos"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])
