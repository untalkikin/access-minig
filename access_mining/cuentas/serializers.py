from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

Usuario = get_user_model()


class TokenSerializer(TokenObtainPairSerializer):
    """Agrega el rol al JWT para que la app movil decida que pantallas mostrar."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["rol"] = user.rol
        return token


class UsuarioSerializer(serializers.ModelSerializer):
    tiene_persona = serializers.SerializerMethodField()
    empresa = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = ("id", "email", "first_name", "last_name", "telefono", "rol", "tiene_persona", "empresa")
        read_only_fields = fields

    def get_tiene_persona(self, obj) -> bool:
        return hasattr(obj, "persona")

    @extend_schema_field({"type": "object", "nullable": True, "properties": {
        "id": {"type": "integer"}, "nombre": {"type": "string"}, "estado": {"type": "string"}}})
    def get_empresa(self, obj):
        empresa = getattr(obj, "empresa_responsable", None) or getattr(getattr(obj, "persona", None), "empresa", None)
        if empresa is None:
            return None
        return {"id": empresa.id, "nombre": str(empresa), "estado": empresa.estado}
