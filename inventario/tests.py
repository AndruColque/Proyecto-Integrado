from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Cuenta

from .models import Categoria, Lote, Producto, Salida, UnidadMedida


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
            responsable=self.responsable,
        )

        with self.assertRaises(ValidationError):
            salida.save()

        self.lote.refresh_from_db()
        self.producto.refresh_from_db()
        self.assertEqual(self.lote.existencias, 10)
        self.assertEqual(self.producto.stock, 10)
        self.assertEqual(Salida.objects.count(), 0)
