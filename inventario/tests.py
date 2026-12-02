from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Cuenta

from .forms import EntradaForm, SalidaForm
from .models import Categoria, Entrada, Lote, Producto, Salida, UnidadMedida


class ProductoStockTest(TestCase):
	def setUp(self):
		self.categoria = Categoria.objects.create(nombre="Bebidas")
		self.unidad = UnidadMedida.objects.create(nombre="Unidad", simbolo="ud")

	def crear_producto(self, stock, esta_activo=True):
		return Producto.objects.create(
			codigo="PROD-001",
			nombre="Producto de prueba",
			categoria=self.categoria,
			unidad_medida=self.unidad,
			stock=stock,
			esta_activo=esta_activo,
		)

	def test_stock_cero_desactiva_producto(self):
		producto = self.crear_producto(stock=0)

		self.assertFalse(producto.esta_activo)

	def test_stock_cero_desactiva_producto_al_actualizar_stock(self):
		producto = self.crear_producto(stock=5)
		producto.stock = 0
		producto.save(update_fields=["stock"])

		producto.refresh_from_db()
		self.assertFalse(producto.esta_activo)

	def test_stock_positivo_activa_producto(self):
		producto = self.crear_producto(stock=5, esta_activo=False)

		self.assertTrue(producto.esta_activo)

	def test_stock_positivo_activa_producto_al_actualizar_stock(self):
		producto = self.crear_producto(stock=0)
		producto.stock = 5
		producto.save(update_fields=["stock"])

		producto.refresh_from_db()
		self.assertTrue(producto.esta_activo)


class SalidaStockTest(TestCase):
    def setUp(self):
        categoria = Categoria.objects.create(nombre="Insumos")
        unidad = UnidadMedida.objects.create(nombre="Unidad", simbolo="ud")
        self.producto = Producto.objects.create(
            codigo="PROD-SALIDA",
            nombre="Producto de salida",
            categoria=categoria,
            unidad_medida=unidad,
        )
        self.lote = Lote.objects.create(
            producto=self.producto,
            identificador="LOTE-SALIDA",
            existencias=10,
        )
        self.responsable = get_user_model().objects.create_user(
            username="responsable",
            email="responsable@example.com",
        )
        Cuenta.objects.create(
            usuario=self.responsable,
            correo=self.responsable.email,
            correo_verificado=True,
        )
        self.client.force_login(self.responsable)

    def test_salida_descuenta_lote_y_actualiza_hu002(self):
        Salida(
            producto=self.producto,
            lote=self.lote,
            cantidad=3,
            motivo=Salida.Motivo.VENTA,
            responsable=self.responsable,
        ).save()

        self.lote.refresh_from_db()
        self.producto.refresh_from_db()
        self.assertEqual(self.lote.existencias, 7)
        self.assertEqual(self.producto.stock, 7)

        response = self.client.get(reverse("inventario"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["resumen_general"]["unidades_disponibles"], 7)
        self.assertEqual(response.context["productos_tienda"][0].stock_tienda, 7)

    def test_salida_superior_al_stock_no_modifica_existencias(self):
        salida = Salida(
            producto=self.producto,
            lote=self.lote,
            cantidad=11,
            motivo=Salida.Motivo.VENTA,
            responsable=self.responsable,
        )

        with self.assertRaises(ValidationError):
            salida.save()

        self.lote.refresh_from_db()
        self.producto.refresh_from_db()
        self.assertEqual(self.lote.existencias, 10)
        self.assertEqual(self.producto.stock, 10)
        self.assertEqual(Salida.objects.count(), 0)


class MotivoMovimientoTest(TestCase):
    def setUp(self):
        categoria = Categoria.objects.create(nombre="Cuidado")
        unidad = UnidadMedida.objects.create(nombre="Unidad", simbolo="ud")
        self.producto = Producto.objects.create(
            codigo="PROD-MOTIVO",
            nombre="Producto con motivo",
            categoria=categoria,
            unidad_medida=unidad,
        )
        self.lote = Lote.objects.create(
            producto=self.producto,
            identificador="LOTE-MOTIVO",
            existencias=10,
        )
        self.responsable = get_user_model().objects.create_user(
            username="responsable-motivo",
            email="responsable-motivo@example.com",
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(self.responsable)

    def test_formulario_muestra_los_motivos_y_oculta_observaciones_inicialmente(self):
        response = self.client.get(reverse("movimientos"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="submission_key"')
        self.assertContains(response, "Ajuste de inventario")
        self.assertContains(response, "Devolución / reintegración")
        self.assertContains(response, "Uso en salón")
        self.assertContains(response, "Merma")
        self.assertContains(
            response,
            '<div id="campo-observaciones-merma" style="margin-bottom: 12px;" hidden>',
        )
        posiciones = [
            response.content.index(f'for="id_{campo}"'.encode())
            for campo in ("tipo", "motivo", "producto", "lote", "cantidad")
        ]
        self.assertEqual(posiciones, sorted(posiciones))

    def test_vista_registra_entrada_con_motivo(self):
        response = self.client.post(
            reverse("movimientos"),
            {
                "tipo": "entrada",
                "submission_key": uuid4(),
                "producto": self.producto.pk,
                "lote": self.lote.pk,
                "cantidad": 2,
                "motivo": Entrada.Motivo.AJUSTE_INVENTARIO,
            },
        )

        self.assertRedirects(response, reverse("movimientos"))
        entrada = Entrada.objects.get()
        self.assertEqual(entrada.motivo, Entrada.Motivo.AJUSTE_INVENTARIO)

    def test_entrada_guarda_el_motivo_seleccionado(self):
        form = EntradaForm(
            {
                "producto": self.producto.pk,
                "lote": self.lote.pk,
                "cantidad": 2,
                "motivo": Entrada.Motivo.DEVOLUCION_REINTEGRACION,
                "submission_key": uuid4(),
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        entrada = form.save(commit=False)
        entrada.responsable = self.responsable
        entrada.save()

        self.assertEqual(Entrada.objects.get().motivo, Entrada.Motivo.DEVOLUCION_REINTEGRACION)

    def test_merma_exige_y_guarda_observaciones(self):
        datos = {
            "producto": self.producto.pk,
            "lote": self.lote.pk,
            "cantidad": 1,
            "motivo": Salida.Motivo.MERMA,
            "observaciones": "   ",
            "submission_key": uuid4(),
        }
        form = SalidaForm(datos)

        self.assertFalse(form.is_valid())
        self.assertIn("observaciones", form.errors)

        datos["observaciones"] = "Envase dañado"
        form = SalidaForm(datos)
        self.assertTrue(form.is_valid(), form.errors)
        salida = form.save(commit=False)
        salida.responsable = self.responsable
        salida.save()

        salida = Salida.objects.get()
        self.assertEqual(salida.motivo, Salida.Motivo.MERMA)
        self.assertEqual(salida.observaciones, "Envase dañado")

    def test_vista_registra_merma_con_observaciones(self):
        submission_key = uuid4()
        response = self.client.post(
            reverse("movimientos"),
            {
                "tipo": "salida",
                "submission_key": submission_key,
                "producto": self.producto.pk,
                "lote": self.lote.pk,
                "cantidad": 1,
                "motivo": Salida.Motivo.MERMA,
                "observaciones": "Producto vencido",
            },
        )

        self.assertRedirects(response, reverse("movimientos"))
        salida = Salida.objects.get()
        self.assertEqual(salida.motivo, Salida.Motivo.MERMA)
        self.assertEqual(salida.observaciones, "Producto vencido")

        formulario_vacio = self.client.get(reverse("movimientos"))
        form = formulario_vacio.context["movimiento_form"]
        self.assertFalse(form.is_bound)
        self.assertIsNone(form["producto"].value())
        self.assertIsNone(form["lote"].value())
        self.assertIsNone(form["cantidad"].value())
        self.assertIsNone(form["motivo"].value())
        self.assertNotEqual(form["submission_key"].value(), submission_key)

    def test_doble_envio_de_salida_descuenta_stock_una_sola_vez(self):
        submission_key = uuid4()
        datos = {
            "tipo": "salida",
            "submission_key": submission_key,
            "producto": self.producto.pk,
            "lote": self.lote.pk,
            "cantidad": 2,
            "motivo": Salida.Motivo.VENTA,
        }

        primera_respuesta = self.client.post(reverse("movimientos"), datos)
        segunda_respuesta = self.client.post(reverse("movimientos"), datos)

        self.assertRedirects(primera_respuesta, reverse("movimientos"))
        self.assertRedirects(segunda_respuesta, reverse("movimientos"))
        self.assertEqual(Salida.objects.count(), 1)
        self.lote.refresh_from_db()
        self.producto.refresh_from_db()
        self.assertEqual(self.lote.existencias, 8)
        self.assertEqual(self.producto.stock, 8)

    def test_vista_rechaza_merma_sin_observaciones(self):
        response = self.client.post(
            reverse("movimientos"),
            {
                "tipo": "salida",
                "submission_key": uuid4(),
                "producto": self.producto.pk,
                "lote": self.lote.pk,
                "cantidad": 1,
                "motivo": Salida.Motivo.MERMA,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ingresa las observaciones de la merma.")
        self.assertEqual(Salida.objects.count(), 0)

    def test_historial_y_csv_muestran_motivo_y_observaciones(self):
        Salida.objects.create(
            producto=self.producto,
            lote=self.lote,
            cantidad=1,
            motivo=Salida.Motivo.MERMA,
            observaciones="Envase dañado",
            responsable=self.responsable,
        )

        response = self.client.get(reverse("historial_movimientos"))

        self.assertEqual(response.status_code, 200)
        movimiento = response.context["page_obj"][0]
        self.assertEqual(movimiento["motivo_texto"], "Merma")
        self.assertEqual(movimiento["observaciones_texto"], "Envase dañado")
        self.assertContains(response, "Envase dañado")

        exportacion = self.client.get(reverse("exportar_historial_movimientos"))
        contenido = b"".join(exportacion.streaming_content).decode("utf-8-sig")
        self.assertIn("Motivo", contenido)
        self.assertIn("Merma", contenido)
        self.assertIn("Envase dañado", contenido)

    def test_otros_motivos_no_guardan_observaciones(self):
        form = SalidaForm(
            {
                "producto": self.producto.pk,
                "lote": self.lote.pk,
                "cantidad": 1,
                "motivo": Salida.Motivo.VENTA,
                "observaciones": "No corresponde a una merma",
                "submission_key": uuid4(),
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        salida = form.save(commit=False)
        self.assertIsNone(salida.observaciones)
