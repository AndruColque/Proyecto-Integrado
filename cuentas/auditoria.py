from .models import Bitacora


def registrar_bitacora(request, accion, entidad, entidad_id="", anterior=None, nuevo=None):
    direccion_ip = request.META.get("REMOTE_ADDR")
    return Bitacora.objects.create(
        ejecutor=request.user if getattr(request.user, "is_authenticated", False) else None,
        accion=accion,
        entidad=entidad,
        entidad_id=str(entidad_id),
        valor_anterior=anterior or {},
        valor_nuevo=nuevo or {},
        direccion_ip=direccion_ip,
    )
