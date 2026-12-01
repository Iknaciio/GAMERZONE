from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm

from .models import Perfil

User = get_user_model()


class BootstrapMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            w = campo.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = "form-check-input"
            elif isinstance(w, forms.Select):
                w.attrs["class"] = "form-select"
            else:
                w.attrs["class"] = "form-control"


class LoginForm(BootstrapMixin, AuthenticationForm):
    pass


class CambiarClaveForm(BootstrapMixin, PasswordChangeForm):
    pass


class RegistroForm(BootstrapMixin, UserCreationForm):
    first_name = forms.CharField(label="Nombre", max_length=60)
    last_name = forms.CharField(label="Apellido", max_length=60)
    email = forms.EmailField(label="Correo electrónico")

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con este correo.")
        return email


class PerfilForm(BootstrapMixin, forms.ModelForm):
    """Edita datos del usuario y de su perfil en un mismo formulario."""
    first_name = forms.CharField(label="Nombre", max_length=60)
    last_name = forms.CharField(label="Apellido", max_length=60)
    email = forms.EmailField(label="Correo electrónico")

    class Meta:
        model = Perfil
        fields = ("telefono", "direccion")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        u = self.instance.user
        self.fields["first_name"].initial = u.first_name
        self.fields["last_name"].initial = u.last_name
        self.fields["email"].initial = u.email
        self.order_fields(["first_name", "last_name", "email", "telefono", "direccion"])

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.user_id).exists():
            raise forms.ValidationError("Ese correo ya está en uso.")
        return email

    def clean_telefono(self):
        tel = self.cleaned_data["telefono"].strip()
        if tel and not tel.replace("+", "").replace(" ", "").isdigit():
            raise forms.ValidationError("El teléfono solo puede contener números, espacios y '+'.")
        return tel

    def save(self, commit=True):
        perfil = super().save(commit=False)
        u = perfil.user
        u.first_name = self.cleaned_data["first_name"]
        u.last_name = self.cleaned_data["last_name"]
        u.email = self.cleaned_data["email"]
        if commit:
            u.save()
            perfil.save()
        return perfil
