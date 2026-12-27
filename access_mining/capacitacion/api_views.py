from django.http import HttpResponse
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from api.permisos import TienePersona

from . import qr, services
from .models import Certificacion, Inscripcion
from .serializers import (
    AvanceSerializer,
    CertificacionSerializer,
    CursoSerializer,
    ExamenSerializer,
    InscripcionSerializer,
    ReenviarSerializer,
    RespuestasSerializer,
    ResultadoSerializer,
)


class CursoViewSet(viewsets.ReadOnlyModelViewSet):
    """Catalogo de capacitaciones disponibles."""

    permission_classes = [TienePersona]
    serializer_class = CursoSerializer

    def get_queryset(self):
        return services.cursos_disponibles()


class InscripcionViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    """Mis cursos: inscribirme, reportar avance del video, presentar examen."""

    permission_classes = [TienePersona]
    serializer_class = InscripcionSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Inscripcion.objects.none()
        return Inscripcion.objects.filter(persona=self.request.user.persona).select_related("curso")

    def perform_create(self, serializer):
        serializer.instance = services.inscribir(self.request.user.persona, serializer.validated_data["curso"])

    @extend_schema(request=AvanceSerializer, responses=InscripcionSerializer)
    @action(detail=True, methods=["post"])
    def avance(self, request, pk=None):
        s = AvanceSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        inscripcion = services.registrar_avance(self.get_object(), s.validated_data["posicion"])
        return Response(self.get_serializer(inscripcion).data)

    @extend_schema(
        methods=["GET"], responses=ExamenSerializer,
        description="Inicia (o retoma) el examen. Las opciones no indican cual es la correcta.",
    )
    @extend_schema(methods=["POST"], request=RespuestasSerializer, responses=ResultadoSerializer)
    @action(detail=True, methods=["get", "post"])
    def examen(self, request, pk=None):
        inscripcion = self.get_object()
        intento = services.iniciar_examen(inscripcion)
        if request.method == "GET":
            return Response(ExamenSerializer({
                "intento": intento.pk,
                "calificacion_minima": inscripcion.curso.calificacion_minima,
                "preguntas": services.preguntas_de_intento(intento),
            }).data)
        s = RespuestasSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        intento = services.calificar(intento, s.validated_data["respuestas"])
        return Response(ResultadoSerializer(intento).data)

    @extend_schema(request=None, responses=InscripcionSerializer)
    @action(detail=True, methods=["post"])
    def renovar(self, request, pk=None):
        inscripcion = services.renovar(self.get_object())
        return Response(self.get_serializer(inscripcion).data)


class CertificacionViewSet(viewsets.ReadOnlyModelViewSet):
    """Mis certificaciones y su QR de acceso."""

    permission_classes = [TienePersona]
    serializer_class = CertificacionSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Certificacion.objects.none()
        return Certificacion.objects.filter(persona=self.request.user.persona).select_related("curso", "persona")

    @extend_schema(responses={(200, "image/png"): OpenApiResponse(description="Imagen PNG del QR")})
    @action(detail=True, methods=["get"], url_path="qr.png")
    def qr_png(self, request, pk=None):
        cert = self.get_object()
        if not cert.vigente:
            return Response({"detail": "La certificacion no esta vigente."}, status=status.HTTP_404_NOT_FOUND)
        respuesta = HttpResponse(qr.png(qr.contenido(cert)), content_type="image/png")
        respuesta["Cache-Control"] = "private, no-store"
        return respuesta

    @extend_schema(request=ReenviarSerializer, responses=CertificacionSerializer)
    @action(detail=True, methods=["post"])
    def reenviar(self, request, pk=None):
        s = ReenviarSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        cert = services.reenviar_certificacion(self.get_object(), rotar=s.validated_data["nuevo"])
        return Response(self.get_serializer(cert).data)
