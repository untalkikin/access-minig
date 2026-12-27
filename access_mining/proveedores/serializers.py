from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .curp import ENTIDADES, SEXOS
from .models import EmpresaProveedora, Persona, validar_rfc


class RegistroEmpresaSerializer(serializers.Serializer):
    # Empresa
    razon_social = serializers.CharField(max_length=200)
    nombre_comercial = serializers.CharField(max_length=150, required=False, allow_blank=True)
    rfc = serializers.CharField(max_length=13, validators=[validar_rfc])
    giro = serializers.CharField(max_length=150)
    direccion = serializers.CharField(max_length=250, required=False, allow_blank=True)
    telefono = serializers.CharField(max_length=15)
    email = serializers.EmailField(help_text="Correo de la empresa")
    # Responsable (sera su usuario para entrar al sistema)
    responsable_nombre = serializers.CharField(max_length=150)
    responsable_apellidos = serializers.CharField(max_length=150)
    responsable_email = serializers.EmailField()
    responsable_telefono = serializers.CharField(max_length=15)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, datos):
        validate_password(datos["password"])
        return datos

    def a_servicio(self):
        d = self.validated_data
        empresa = {k: d.get(k, "") for k in ("razon_social", "nombre_comercial", "rfc", "giro", "direccion", "telefono", "email")}
        responsable = {
            "nombre": d["responsable_nombre"],
            "apellidos": d["responsable_apellidos"],
            "email": d["responsable_email"],
            "telefono": d["responsable_telefono"],
        }
        return {"empresa": empresa, "responsable": responsable, "password": d["password"]}


class EmpresaSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmpresaProveedora
        fields = ("id", "razon_social", "nombre_comercial", "rfc", "giro", "direccion", "telefono", "email",
                  "estado", "motivo_estado", "creado")
        read_only_fields = fields


class PersonaSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(read_only=True)
    sexo = serializers.ChoiceField(choices=list(SEXOS.items()))
    entidad_nacimiento = serializers.ChoiceField(choices=list(ENTIDADES.items()))

    class Meta:
        model = Persona
        fields = ("id", "nombre", "apellido_paterno", "apellido_materno", "nombre_completo", "curp",
                  "fecha_nacimiento", "sexo", "entidad_nacimiento", "telefono", "email", "puesto", "foto",
                  "activo", "creado")
        read_only_fields = ("id", "activo", "creado")
        # La unicidad de CURP/correo la revisa el servicio con mensajes claros.
        extra_kwargs = {"curp": {"validators": []}}


class PersonaActualizarSerializer(serializers.ModelSerializer):
    """Datos de identidad bloqueados: solo contacto, puesto y foto."""

    class Meta:
        model = Persona
        fields = ("telefono", "puesto", "foto")


class ValidarCurpSerializer(serializers.Serializer):
    curp = serializers.CharField(max_length=18)
    nombre = serializers.CharField()
    apellido_paterno = serializers.CharField()
    apellido_materno = serializers.CharField(required=False, allow_blank=True)
    fecha_nacimiento = serializers.DateField()
    sexo = serializers.ChoiceField(choices=list(SEXOS.items()))
    entidad_nacimiento = serializers.ChoiceField(choices=list(ENTIDADES.items()))


class AsignarCursoSerializer(serializers.Serializer):
    curso = serializers.IntegerField()
