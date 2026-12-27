from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from api.permisos import EsResponsableEmpresa
from api.throttles import RegistroThrottle
from capacitacion import services as cap_services
from capacitacion.models import Curso
from capacitacion.serializers import InscripcionSerializer

from . import services
from .models import Persona
from .serializers import (
    AsignarCursoSerializer,
    EmpresaSerializer,
    PersonaActualizarSerializer,
    PersonaSerializer,
    RegistroEmpresaSerializer,
    ValidarCurpSerializer,
)


class RegistroEmpresaView(APIView):
    """Registro publico de una empresa proveedora (queda pendiente de aprobacion)."""

    permission_classes = [AllowAny]
    throttle_classes = [RegistroThrottle]

    @extend_schema(request=RegistroEmpresaSerializer, responses={201: EmpresaSerializer})
    def post(self, request):
        s = RegistroEmpresaSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        empresa = services.registrar_empresa(**s.a_servicio())
        return Response(EmpresaSerializer(empresa).data, status=status.HTTP_201_CREATED)


class MiEmpresaView(APIView):
    permission_classes = [EsResponsableEmpresa]

    @extend_schema(responses=EmpresaSerializer)
    def get(self, request):
        return Response(EmpresaSerializer(request.user.empresa_responsable).data)


class ValidarCurpView(APIView):
    """Revisa la CURP contra los datos antes de guardar (para validar en vivo en el formulario)."""

    permission_classes = [EsResponsableEmpresa]

    @extend_schema(request=ValidarCurpSerializer, responses={200: None})
    def post(self, request):
        s = ValidarCurpSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        curp = services.comprobar_curp(s.validated_data)
        return Response({"valida": True, "curp": curp})


class TrabajadorViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Personal de MI empresa. Un responsable nunca ve personal de otra empresa."""

    permission_classes = [EsResponsableEmpresa]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Persona.objects.none()
        qs = self.request.user.empresa_responsable.personal.all()
        if self.request.query_params.get("incluir_bajas") != "1":
            qs = qs.filter(activo=True)
        return qs

    def get_serializer_class(self):
        if self.action == "partial_update":
            return PersonaActualizarSerializer
        if self.action == "asignar_curso":
            return AsignarCursoSerializer
        return PersonaSerializer

    def perform_create(self, serializer):
        datos = {k: v for k, v in serializer.validated_data.items()}
        serializer.instance = services.alta_trabajador(self.request.user.empresa_responsable, datos)

    def perform_update(self, serializer):
        serializer.instance = services.actualizar_trabajador(serializer.instance, serializer.validated_data)

    def perform_destroy(self, instance):
        services.baja_trabajador(instance)  # baja logica, nunca borrado fisico

    @extend_schema(request=AsignarCursoSerializer, responses=InscripcionSerializer)
    @action(detail=True, methods=["post"], url_path="asignar-curso")
    def asignar_curso(self, request, pk=None):
        persona = self.get_object()
        s = AsignarCursoSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        curso = get_object_or_404(Curso, pk=s.validated_data["curso"], activo=True)
        inscripcion = cap_services.inscribir(persona, curso, por_empresa=True)
        return Response(InscripcionSerializer(inscripcion, context={"request": request}).data)
