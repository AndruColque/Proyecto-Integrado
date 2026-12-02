from django.contrib.auth.models import Group


NOMBRE_GRUPO_ADMINISTRADOR = "ADMIN_SYS"


def es_administrador(usuario):
    if not usuario or not usuario.is_authenticated:
        return False
    if usuario.is_superuser:
        return True
    if usuario.pk is None:
        return False
    return usuario.groups.filter(name=NOMBRE_GRUPO_ADMINISTRADOR).exists()
