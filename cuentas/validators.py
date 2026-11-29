from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class PasswordComplexityValidator:
    def validate(self, password, user=None):
        requirements = (
            (any(char.isupper() for char in password), _("una letra mayúscula")),
            (any(char.islower() for char in password), _("una letra minúscula")),
            (any(char.isdigit() for char in password), _("un número")),
            (
                any(not char.isalnum() and not char.isspace() for char in password),
                _("un símbolo especial"),
            ),
        )
        missing = [description for met, description in requirements if not met]
        if missing:
            raise ValidationError(
                _("La contraseña debe contener al menos: %(requirements)s."),
                params={"requirements": ", ".join(missing)},
                code="password_complexity",
            )

    def get_help_text(self):
        return _("Incluye una mayúscula, una minúscula, un número y un símbolo especial.")
