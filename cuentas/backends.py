from django.contrib.auth.backends import ModelBackend

from .models import Cuenta


class EmailVerificationBackend(ModelBackend):
    def user_can_authenticate(self, user):
        if not super().user_can_authenticate(user):
            return False

        try:
            cuenta = user.cuenta
        except Cuenta.DoesNotExist:
            return user.is_superuser

        return cuenta.correo_verificado
