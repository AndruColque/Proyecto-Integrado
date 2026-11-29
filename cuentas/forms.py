from django import forms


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
