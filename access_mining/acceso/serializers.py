from rest_framework import serializers

from proveedores.models import Persona

from .models import RegistroAcceso


class EscaneoSerializer(serializers.Serializer):
    qr = serializers.CharField(max_length=500, help_text="Texto leido del codigo QR.")
    tipo = serializers.ChoiceField(
        choices=RegistroAcceso.Tipo.choices, required=False, allow_blank=True,
        help_text="Vacio = se deduce (entrada si esta fuera, salida si esta dentro).",
    )
    caseta = serializers.CharField(max_length=50, required=False, allow_blank=True)
    observaciones = serializers.CharField(max_length=250, required=False, allow_blank=True)


class PersonaCasetaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre_completo = serializers.CharField()
    curp = serializers.CharField()
    empresa = serializers.CharField()
    puesto = serializers.CharField()
    foto = serializers.URLField(allow_null=True, help_text="URL de la foto para cotejar.")


class ResultadoEscaneoSerializer(serializers.Serializer):
    permitido = serializers.BooleanField()
    registro_resultado = serializers.CharField()
    tipo = serializers.CharField()
    motivo = serializers.CharField()
    mensaje = serializers.CharField()
    persona = PersonaCasetaSerializer(allow_null=True)
    curso = serializers.CharField(allow_null=True)
    folio = serializers.CharField(allow_null=True)
    vence = serializers.DateField(allow_null=True)
    registro = serializers.IntegerField()


class RegistroAccesoSerializer(serializers.ModelSerializer):
    persona = serializers.CharField(source="persona.__str__", default=None)
    empresa = serializers.CharField(source="persona.empresa.__str__", default=None)
    guardia = serializers.CharField(source="guardia.__str__")

    class Meta:
        model = RegistroAcceso
        fields = ("id", "momento", "tipo", "resultado", "motivo", "persona", "empresa", "guardia", "caseta")


class PersonaDentroSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField()
    empresa = serializers.CharField(source="empresa.__str__")
    desde = serializers.DateTimeField()

    class Meta:
        model = Persona
        fields = ("id", "nombre_completo", "empresa", "puesto", "telefono", "desde")
