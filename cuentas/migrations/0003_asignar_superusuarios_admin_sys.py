from django.db import migrations


NOMBRE_GRUPO_ADMINISTRADOR = "ADMIN_SYS"


def asignar_superusuarios(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("auth", "User")

    grupo, _ = Group.objects.get_or_create(name=NOMBRE_GRUPO_ADMINISTRADOR)
    superusuarios = User.objects.filter(is_superuser=True, is_active=True)

    for superusuario in superusuarios:
        superusuario.groups.add(grupo)


def revertir_asignacion(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("auth", "User")

    grupo = Group.objects.filter(name=NOMBRE_GRUPO_ADMINISTRADOR).first()
    if grupo is None:
        return

    superusuarios = User.objects.filter(is_superuser=True, is_active=True)
    for superusuario in superusuarios:
        superusuario.groups.remove(grupo)


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0002_cuenta_correo_verificado_and_more"),
    ]

    operations = [
        migrations.RunPython(asignar_superusuarios, revertir_asignacion),
    ]
