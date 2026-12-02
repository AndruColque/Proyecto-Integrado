from django.db import migrations


ROLES_BASE = (
    (
        "ADMIN_SYS",
        "Administrador del Sistema",
        "Control total sobre configuración, seguridad, usuarios, roles, "
        "grupos y supervisión integral.",
        True,
        False,
    ),
    (
        "GESTOR_OP",
        "Gestor Operativo / Supervisor",
        "Supervisión de operaciones diarias, aprobación y reportes gerenciales.",
        False,
        True,
    ),
    (
        "OPERADOR",
        "Operador / Analista Funcional",
        "Ejecuta tareas operativas cotidianas sin acceso administrativo.",
        False,
        True,
    ),
    (
        "AUDITOR",
        "Auditor / Control Interno",
        "Acceso exclusivo de solo lectura y exportación.",
        False,
        True,
    ),
    (
        "CONSULTA",
        "Usuario Consulta / Invitado",
        "Acceso restringido a visualización autorizada.",
        False,
        True,
    ),
)


def crear_roles_base(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    RolSistema = apps.get_model("cuentas", "RolSistema")

    for codigo, nombre, descripcion, protegido, personalizable in ROLES_BASE:
        grupo, _ = Group.objects.get_or_create(name=codigo)
        RolSistema.objects.update_or_create(
            grupo=grupo,
            defaults={
                "codigo": codigo,
                "nombre": nombre,
                "descripcion": descripcion,
                "protegido": protegido,
                "personalizable": personalizable,
                "activo": True,
            },
        )


def revertir_roles_base(apps, schema_editor):
    RolSistema = apps.get_model("cuentas", "RolSistema")
    RolSistema.objects.filter(
        codigo__in=[codigo for codigo, *_ in ROLES_BASE]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0004_rolsistema"),
    ]

    operations = [
        migrations.RunPython(crear_roles_base, revertir_roles_base),
    ]
