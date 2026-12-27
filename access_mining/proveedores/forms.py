from django import forms
from django.contrib.auth.password_validation import validate_password

from .curp import ENTIDADES, SEXOS
from .models import EmpresaProveedora, Persona


class BootstrapMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            clase = "form-select" if isinstance(campo.widget, forms.Select) else "form-control"
            if isinstance(campo.widget, forms.CheckboxInput):
                clase = "form-check-input"
            campo.widget.attrs.setdefault("class", clase)


class RegistroEmpresaForm(BootstrapMixin, forms.ModelForm):
    responsable_nombre = forms.CharField(label="Nombre(s)", max_length=150)
    responsable_apellidos = forms.CharField(label="Apellidos", max_length=150)
    responsable_email = forms.EmailField(label="Correo (sera tu usuario)")
    responsable_telefono = forms.CharField(label="Telefono", max_length=15)
    password1 = forms.CharField(label="Contrasena", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirma la contrasena", widget=forms.PasswordInput)

    class Meta:
        model = EmpresaProveedora
        fields = ("razon_social", "nombre_comercial", "rfc", "giro", "direccion", "telefono", "email")
        labels = {"email": "Correo de la empresa", "telefono": "Telefono de la empresa"}

    def validate_unique(self):
        pass  # la unicidad del RFC la revisa el servicio

    def clean(self):
        datos = super().clean()
        p1, p2 = datos.get("password1"), datos.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Las contrasenas no coinciden.")
        elif p1:
            try:
                validate_password(p1)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return datos

    def a_servicio(self):
        d = self.cleaned_data
        return {
            "empresa": {k: d.get(k, "") for k in self.Meta.fields},
            "responsable": {
                "nombre": d["responsable_nombre"],
                "apellidos": d["responsable_apellidos"],
                "email": d["responsable_email"],
                "telefono": d["responsable_telefono"],
            },
            "password": d["password1"],
        }


class PersonaForm(BootstrapMixin, forms.ModelForm):
    sexo = forms.ChoiceField(choices=[("", "---")] + list(SEXOS.items()))
    entidad_nacimiento = forms.ChoiceField(
        label="Lugar de nacimiento", choices=[("", "---")] + list(ENTIDADES.items())
    )

    class Meta:
        model = Persona
        fields = ("nombre", "apellido_paterno", "apellido_materno", "fecha_nacimiento", "sexo",
                  "entidad_nacimiento", "curp", "telefono", "email", "puesto", "foto")
        widgets = {"fecha_nacimiento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def validate_unique(self):
        pass  # CURP/correo duplicados: el servicio da el mensaje correcto


class PersonaEditarForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Persona
        fields = ("telefono", "puesto", "foto")
