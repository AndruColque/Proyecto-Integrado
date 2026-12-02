from django import forms
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError

import re


class LoginForm(forms.Form):
    email = forms.CharField(
        max_length=254,
        label="Correo electrónico",
        widget=forms.TextInput(
            attrs={
                "autocomplete": "username",
                "autofocus": True,
                "class": "control",
                "inputmode": "email",
                "placeholder": "nombre@ejemplo.com",
                "required": True,
            }
        ),
    )
    password = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
                "class": "control",
                "placeholder": "Ingresa tu contraseña",
                "required": True,
            }
        ),
    )


NOMBRES_REGEX = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ -]{2,60}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{4,25}$")


class CrearUsuarioForm(forms.Form):
    nombre = forms.CharField(
        max_length=60,
        label="Nombre",
        widget=forms.TextInput(attrs={"placeholder": "Ej. María"}),
    )
    apellidos = forms.CharField(
        max_length=60,
        label="Apellidos",
        widget=forms.TextInput(attrs={"placeholder": "Ej. Torres Gómez"}),
    )
    correo = forms.EmailField(
        max_length=120,
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={"placeholder": "nombre@correo.com"}),
    )
    username = forms.CharField(
        max_length=25,
        label="Nombre de usuario",
        widget=forms.TextInput(attrs={"placeholder": "Ej. maria.torres"}),
    )
    rol = forms.ModelChoiceField(
        queryset=Group.objects.filter(
            name__in=("GESTOR_OP", "OPERADOR", "AUDITOR", "CONSULTA")
        ).order_by("name"),
        label="Rol",
        empty_label="Selecciona un rol",
    )
    activo = forms.BooleanField(
        required=False,
        initial=True,
        label="Usuario activo",
    )

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()
        if not NOMBRES_REGEX.fullmatch(nombre):
            raise ValidationError(
                "Ingrese un nombre válido (solo letras, entre 2 y 60 caracteres)."
            )
        return nombre

    def clean_apellidos(self):
        apellidos = self.cleaned_data["apellidos"].strip()
        if not NOMBRES_REGEX.fullmatch(apellidos):
            raise ValidationError(
                "Ingrese un nombre válido (solo letras, entre 2 y 60 caracteres)."
            )
        return apellidos

    def clean_correo(self):
        correo = self.cleaned_data["correo"].strip().lower()
        if len(correo) > 120:
            raise ValidationError(
                "El formato del correo electrónico no es válido "
                "(ejemplo: usuario@empresa.com)."
            )

        from django.contrib.auth import get_user_model
        from cuentas.models import Cuenta

        User = get_user_model()
        if Cuenta.objects.filter(correo__iexact=correo).exists():
            raise ValidationError(
                "El correo electrónico ingresado ya se encuentra registrado en el sistema."
            )
        if User.objects.filter(email__iexact=correo).exists():
            raise ValidationError(
                "El correo electrónico ingresado ya se encuentra registrado en el sistema."
            )
        return correo

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if not USERNAME_REGEX.fullmatch(username):
            raise ValidationError(
                "El nombre de usuario no está disponible o contiene caracteres no permitidos."
            )

        from django.contrib.auth import get_user_model

        if get_user_model().objects.filter(username__iexact=username).exists():
            raise ValidationError(
                "El nombre de usuario no está disponible o contiene caracteres no permitidos."
            )
        return username


class EditarUsuarioForm(forms.Form):
    nombre = forms.CharField(
        max_length=60,
        label="Nombre",
    )
    apellidos = forms.CharField(
        max_length=60,
        label="Apellidos",
    )
    correo = forms.EmailField(
        max_length=120,
        label="Correo electrónico",
    )
    rol = forms.ModelChoiceField(
        queryset=Group.objects.filter(
            name__in=("GESTOR_OP", "OPERADOR", "AUDITOR", "CONSULTA")
        ).order_by("name"),
        label="Rol",
    )
    activo = forms.BooleanField(
        required=False,
        label="Usuario activo",
    )

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        if usuario is not None and (
            usuario.is_superuser
            or usuario.groups.filter(name="ADMIN_SYS").exists()
        ):
            rol_actual = usuario.groups.filter(
                name__in=(
                    "ADMIN_SYS",
                    "GESTOR_OP",
                    "OPERADOR",
                    "AUDITOR",
                    "CONSULTA",
                )
            ).first()
            self.fields["rol"].queryset = (
                Group.objects.filter(pk=rol_actual.pk)
                if rol_actual
                else Group.objects.none()
            )
            self.fields["rol"].required = False
            self.fields["rol"].disabled = True

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()
        if not NOMBRES_REGEX.fullmatch(nombre):
            raise ValidationError(
                "Ingrese un nombre válido (solo letras, entre 2 y 60 caracteres)."
            )
        return nombre

    def clean_apellidos(self):
        apellidos = self.cleaned_data["apellidos"].strip()
        if not NOMBRES_REGEX.fullmatch(apellidos):
            raise ValidationError(
                "Ingrese un nombre válido (solo letras, entre 2 y 60 caracteres)."
            )
        return apellidos

    def clean_correo(self):
        correo = self.cleaned_data["correo"].strip().lower()
        if len(correo) > 120:
            raise ValidationError(
                "El formato del correo electrónico no es válido "
                "(ejemplo: usuario@empresa.com)."
            )

        from django.contrib.auth import get_user_model
        from cuentas.models import Cuenta

        User = get_user_model()
        cuentas = Cuenta.objects.filter(correo__iexact=correo)
        usuarios = User.objects.filter(email__iexact=correo)
        if self.usuario is not None:
            cuentas = cuentas.exclude(usuario=self.usuario)
            usuarios = usuarios.exclude(pk=self.usuario.pk)
        if cuentas.exists() or usuarios.exists():
            raise ValidationError(
                "El correo electrónico ingresado ya se encuentra registrado en el sistema."
            )
        return correo


class EditarGrupoOrganizacionalForm(forms.ModelForm):
    class Meta:
        from cuentas.models import GrupoOrganizacional

        model = GrupoOrganizacional
        fields = (
            "nombre",
            "descripcion",
            "activo",
            "cupo_maximo",
            "minimo_administradores",
        )
        labels = {
            "nombre": "Nombre del grupo",
            "descripcion": "Descripción",
            "activo": "Grupo activo",
            "cupo_maximo": "Cupo máximo",
            "minimo_administradores": "Usuarios administrativos mínimos",
        }
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_cupo_maximo(self):
        cupo = self.cleaned_data["cupo_maximo"]
        if cupo is not None and cupo < 1:
            raise ValidationError("El cupo máximo debe ser al menos 1.")
        return cupo

    def clean(self):
        cleaned = super().clean()
        activo = cleaned.get("activo")
        cupo = cleaned.get("cupo_maximo")
        if activo and cupo is not None:
            usuarios_activos = self.instance.cantidad_usuarios_activos()
            if usuarios_activos > cupo:
                raise ValidationError(
                    "El cupo máximo no puede ser menor que la cantidad "
                    "actual de usuarios activos."
                )
        return cleaned
