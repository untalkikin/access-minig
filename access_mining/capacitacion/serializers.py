from rest_framework import serializers

from . import qr, services
from .models import Certificacion, Curso, Inscripcion, Intento


class CursoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Curso
        fields = ("id", "nombre", "descripcion", "dirigido_a", "miniatura", "duracion_segundos",
                  "calificacion_minima", "vigencia_dias", "intentos_maximos")


class InscripcionSerializer(serializers.ModelSerializer):
    curso = CursoSerializer(read_only=True)
    curso_id = serializers.PrimaryKeyRelatedField(
        source="curso", queryset=Curso.objects.filter(activo=True), write_only=True
    )
    porcentaje_visto = serializers.IntegerField(read_only=True)
    segundos_requeridos = serializers.IntegerField(source="curso.segundos_requeridos", read_only=True)
    intentos_restantes = serializers.SerializerMethodField()
    video_url = serializers.SerializerMethodField()
    certificacion_vigente = serializers.SerializerMethodField()

    class Meta:
        model = Inscripcion
        fields = ("id", "curso", "curso_id", "estado", "asignada_por_empresa", "segundos_vistos",
                  "segundos_requeridos", "porcentaje_visto", "intentos_usados", "intentos_restantes",
                  "video_url", "certificacion_vigente")
        read_only_fields = ("estado", "asignada_por_empresa", "segundos_vistos", "intentos_usados")

    def get_intentos_restantes(self, obj) -> int | None:
        return services.intentos_restantes(obj)

    def get_video_url(self, obj) -> str | None:
        request = self.context.get("request")
        url = obj.curso.video.url if obj.curso.video else None
        return request.build_absolute_uri(url) if (request and url) else url

    def get_certificacion_vigente(self, obj) -> int | None:
        cert = (
            Certificacion.objects.filter(persona_id=obj.persona_id, curso_id=obj.curso_id, revocada=False)
            .order_by("-vence")
            .first()
        )
        return cert.pk if cert and cert.vigente else None


class AvanceSerializer(serializers.Serializer):
    posicion = serializers.FloatField(min_value=0, help_text="Segundo actual del reproductor.")


class OpcionExamenSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    texto = serializers.CharField()


class PreguntaExamenSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    texto = serializers.CharField()
    opciones = OpcionExamenSerializer(many=True)


class ExamenSerializer(serializers.Serializer):
    intento = serializers.IntegerField()
    calificacion_minima = serializers.IntegerField()
    preguntas = PreguntaExamenSerializer(many=True)


class RespuestasSerializer(serializers.Serializer):
    respuestas = serializers.DictField(
        child=serializers.IntegerField(), help_text='{"<pregunta_id>": <opcion_id>, ...}'
    )


class ResultadoSerializer(serializers.ModelSerializer):
    estado_inscripcion = serializers.CharField(source="inscripcion.estado")
    intentos_restantes = serializers.SerializerMethodField()
    certificacion = serializers.SerializerMethodField()

    class Meta:
        model = Intento
        fields = ("id", "aciertos", "total", "calificacion", "aprobado", "estado_inscripcion",
                  "intentos_restantes", "certificacion")

    def get_intentos_restantes(self, obj) -> int | None:
        return services.intentos_restantes(obj.inscripcion)

    def get_certificacion(self, obj) -> int | None:
        cert = getattr(obj, "certificacion", None)
        return cert.pk if cert else None


class CertificacionSerializer(serializers.ModelSerializer):
    curso = serializers.CharField(source="curso.nombre")
    persona = serializers.CharField(source="persona.nombre_completo")
    estado = serializers.SerializerMethodField()
    qr = serializers.SerializerMethodField(help_text="Texto a codificar en el QR (la app lo dibuja).")

    class Meta:
        model = Certificacion
        fields = ("id", "folio", "persona", "curso", "calificacion", "emitida", "vence", "estado", "qr")

    def get_estado(self, obj) -> str:
        return obj.estado()

    def get_qr(self, obj) -> str | None:
        return qr.contenido(obj) if obj.vigente else None


class ReenviarSerializer(serializers.Serializer):
    nuevo = serializers.BooleanField(default=False, help_text="Generar un QR nuevo e invalidar el anterior.")
