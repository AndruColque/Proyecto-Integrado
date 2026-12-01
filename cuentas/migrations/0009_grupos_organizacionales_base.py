from django.db import migrations


GRUPOS_BASE = (
    (
        "GRP-01",
        "Administración TI y Seguridad",
        "Acceso total de administración, soporte técnico y gobierno de accesos.",
        "ADMIN_SYS",
        None,
        1,
    ),
    (
        "GRP-02",
        "Supervisión y Jefaturas",
        "Líderes de área encargados de validar operaciones y gestionar equipos.",
        "GESTOR_OP",
        15,
        0,
    ),
    (
        "GRP-03",
        "Operaciones y Gestión Diaria",
        "Personal operativo encargado del ingreso y actualización de información.",
        "OPERADOR",
        None,
        0,
    ),
    (
        "GRP-04",
        "Auditoría y Cumplimiento",
        "Equipo de revisión, fiscalización y trazabilidad de procesos.",
        "AUDITOR",
        None,
        0,
    ),
    (
        "GRP-05",
        "Usuarios Generales / Lectura",
        "Colaboradores externos o áreas de consulta básica.",
        "CONSULTA",
        None,
        0,
    ),
)


def crear_grupos_base(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    GrupoOrganizacional = apps.get_model("cuentas", "GrupoOrganizacional")

    for codigo, nombre, descripcion, nombre_rol, cupo, minimo in GRUPOS_BASE:
        grupo_django, _ = Group.objects.get_or_create(name=nombre_rol)
        GrupoOrganizacional.objects.update_or_create(
            codigo=codigo,
            defaults={
                "nombre": nombre,
                "descripcion": descripcion,
                "grupo_django": grupo_django,
                "activo": True,
                "cupo_maximo": cupo,
                "minimo_administradores": minimo,
            },
        )


def revertir_grupos_base(apps, schema_editor):
    GrupoOrganizacional = apps.get_model("cuentas", "GrupoOrganizacional")
    GrupoOrganizacional.objects.filter(
        codigo__in=[codigo for codigo, *_ in GRUPOS_BASE]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0008_grupoorganizacional"),
    ]

    operations = [
        migrations.RunPython(crear_grupos_base, revertir_grupos_base),
    ]
