from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse

from .models import Categoria, Entrada, Lote, Producto, Salida, UnidadMedida

admin.site.index_title = "Administración de productos"
admin.site.site_header = "Administración de Riza Tus Rizos"
admin.site.site_title = "Riza Tus Rizos"


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre",)
    search_fields = ("nombre",)


@admin.register(UnidadMedida)
class UnidadMedidaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "simbolo")
    search_fields = ("nombre", "simbolo")


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = (
        "codigo", "nombre", "categoria", "unidad_medida",
        "esta_activo", "estado", "fecha_creacion", "stock",
    )
    list_filter = ("esta_activo", "categoria", "unidad_medida")
    search_fields = ("codigo", "nombre")
    list_select_related = ("categoria", "unidad_medida")
    readonly_fields = ("estado", "stock")


@admin.register(Lote)
class LoteAdmin(admin.ModelAdmin):
    list_display = ("identificador", "producto", "existencias", "fecha_vencimiento", "estado")
    list_filter = ("estado",)
    search_fields = ("identificador", "producto__nombre")
    list_select_related = ("producto",)


class MovimientoAdmin(admin.ModelAdmin):
    exclude = ("responsable",)
    list_display = (
        "id",
        "producto",
        "lote",
        "cantidad",
        "motivo_display",
        "fecha",
        "responsable",
    )
    list_filter = ("fecha", "responsable")
    search_fields = ("producto__nombre", "lote__identificador")
    list_select_related = ("producto", "lote", "responsable")

    @admin.display(description="Motivo")
    def motivo_display(self, obj):
        return obj.get_motivo_display() or "Sin especificar"

    def save_model(self, request, obj, form, change):
        if not change:
            obj.responsable = request.user
        super().save_model(request, obj, form, change)

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_actions(self, request):
        acciones = super().get_actions(request)
        acciones.pop("delete_selected", None)
        return acciones

    def delete_view(self, request, object_id, extra_context=None):
        self.message_user(
            request,
            "Los movimientos no se eliminan directamente. Registra el movimiento contrario para corregir.",
            level=messages.ERROR,
        )
        opts = self.model._meta
        return redirect(reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist"))


@admin.register(Entrada)
class EntradaAdmin(MovimientoAdmin):
    pass


@admin.register(Salida)
class SalidaAdmin(MovimientoAdmin):
    pass