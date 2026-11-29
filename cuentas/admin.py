from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.contrib.auth.models import User
from django import forms

from .models import Cuenta, IntentoInicioSesion


def _correo_esta_en_uso(correo, usuario=None, cuenta=None):
    cuentas = Cuenta.objects.filter(correo__iexact=correo)
    usuarios = User.objects.filter(email__iexact=correo)
    if cuenta is not None:
        cuentas = cuentas.exclude(pk=cuenta.pk)
    if usuario is not None:
        cuentas = cuentas.exclude(usuario=usuario)
        usuarios = usuarios.exclude(pk=usuario.pk)
    return cuentas.exists() or usuarios.exists()


class CuentaUserCreationForm(UserCreationForm):
    email = forms.EmailField(label="Correo electrónico")
    username = forms.CharField(required=False, widget=forms.HiddenInput)
    activa = forms.BooleanField(
        required=False,
        initial=True,
        label="Cuenta activa",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email")
        if email:
            email = email.strip().lower()
            cleaned_data["email"] = email
            cleaned_data["username"] = email
            if _correo_esta_en_uso(email):
                self.add_error("email", "Ya existe una cuenta con este correo electrónico.")
        return cleaned_data


class CuentaUserChangeForm(UserChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if Cuenta.objects.filter(usuario=self.instance).exists():
            self.fields["email"].required = True

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _correo_esta_en_uso(email, usuario=self.instance):
            raise forms.ValidationError("Ya existe una cuenta con este correo electrónico.")
        return email


class CuentaAdminForm(forms.ModelForm):
    class Meta:
        model = Cuenta
        fields = "__all__"

    def clean_correo(self):
        correo = self.cleaned_data["correo"].strip().lower()
        if _correo_esta_en_uso(
            correo,
            usuario=self.cleaned_data.get("usuario"),
            cuenta=self.instance if self.instance.pk else None,
        ):
            raise forms.ValidationError("Ya existe una cuenta con este correo electrónico.")
        return correo


admin.site.unregister(User)


@admin.register(User)
class CuentaUserAdmin(UserAdmin):
    add_form = CuentaUserCreationForm
    form = CuentaUserChangeForm
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "username", "password1", "password2", "activa"),
        }),
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        correo = obj.email.strip().lower()
        if correo:
            defaults = {"correo": correo}
            if not change:
                defaults["activa"] = form.cleaned_data["activa"]
            Cuenta.objects.update_or_create(
                usuario=obj,
                defaults=defaults,
            )


@admin.register(Cuenta)
class CuentaAdmin(admin.ModelAdmin):
    form = CuentaAdminForm
    list_display = ("correo", "usuario", "activa", "intentos_fallidos", "bloqueada_hasta")
    list_filter = ("activa",)
    search_fields = ("correo", "usuario__username")
    readonly_fields = ("intentos_fallidos", "bloqueada_hasta")

    def save_model(self, request, obj, form, change):
        obj.correo = obj.correo.strip().lower()
        super().save_model(request, obj, form, change)
        if obj.usuario.email != obj.correo or obj.usuario.is_active != obj.activa:
            obj.usuario.email = obj.correo
            obj.usuario.is_active = obj.activa
            obj.usuario.save(update_fields=("email", "is_active"))


@admin.register(IntentoInicioSesion)
class IntentoInicioSesionAdmin(admin.ModelAdmin):
    list_display = ("correo_ingresado", "fecha", "resultado", "cuenta")
    list_filter = ("resultado", "fecha")
    search_fields = ("correo_ingresado", "cuenta__correo")
    readonly_fields = ("correo_ingresado", "fecha", "resultado", "cuenta")

    def has_add_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("cuentas.view_intentoiniciosesion")

    def has_change_permission(self, request, obj=None):
        return False
