from django import template

from cuentas.roles import es_administrador


register = template.Library()


@register.filter(name="es_administrador")
def es_administrador_filter(usuario):
    return es_administrador(usuario)
