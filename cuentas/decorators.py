from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .roles import es_administrador


def administrador_required(view_func):
    @wraps(view_func)
    @login_required(login_url="login")
    def vista_protegida(request, *args, **kwargs):
        if not es_administrador(request.user):
            raise PermissionDenied(
                "Acceso denegado (403): no cuenta con los permisos necesarios "
                "para realizar esta operación."
            )
        return view_func(request, *args, **kwargs)

    return vista_protegida