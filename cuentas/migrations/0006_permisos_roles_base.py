from django.db import migrations


MODELOS_INVENTARIO = (
    "categoria",
    "unidadmedida",
    "producto",
    "lote",
    "entrada",
    "salida",
)


def permisos_por_acciones(app_labels_modelos, acciones):
    codename_set = {
        f"{accion}_{modelo}"
        for app_label, modelos in app_labels_modelos
        for modelo in modelos
        for accion in acciones
    }
    return codename_set


def asignar_permisos(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")

    inventario_completo = list(MODELOS_INVENTARIO)
    matrices = {
        "ADMIN_SYS": {
            "inventario": inventario_completo,
            "cuentas": ["cuenta", "intentoiniciosesion", "rolsistema"],
            "auth": ["user", "group", "permission"],
        },
        "GESTOR_OP": {
            "inventario": inventario_completo,
        },
        "OPERADOR": {
            "inventario": ("producto", "lote", "entrada", "salida"),
        },
        "AUDITOR": {
            "inventario": ("producto", "lote", "entrada", "salida"),
        },
        "CONSULTA": {
            "inventario": ("producto", "lote"),
        },
    }

    for codigo_grupo, matrices_app in matrices.items():
        grupo = Group.objects.filter(name=codigo_grupo).first()
        if grupo is None:
            continue

        seleccionados = Permission.objects.none()
        for app_label, modelos in matrices_app.items():
            if codigo_grupo == "OPERADOR":
                acciones = ("view", "add", "change")
            elif codigo_grupo == "AUDITOR":
                acciones = ("view",)
            elif codigo_grupo == "CONSULTA":
                acciones = ("view",)
            elif codigo_grupo == "GESTOR_OP":
                acciones = ("view", "add", "change", "delete")
            else:
                acciones = ("view", "add", "change", "delete")

            permisos = Permission.objects.filter(
                content_type__app_label=app_label,
                content_type__model__in=modelos,
                codename__regex=r"^(" + "|".join(acciones) + ")_",
            )
            seleccionados = seleccionados | permisos

        grupo.permissions.set(seleccionados)


def revertir_permisos(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for grupo in Group.objects.filter(
        name__in=("ADMIN_SYS", "GESTOR_OP", "OPERADOR", "AUDITOR", "CONSULTA")
    ):
        grupo.permissions.clear()


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0005_roles_sistema_base"),
    ]

    operations = [
        migrations.RunPython(asignar_permisos, revertir_permisos),
    ]
