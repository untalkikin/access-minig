from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from api.permisos import EsGuardia
from api.throttles import CasetaThrottle

from . import services
from .models import RegistroAcceso
from .serializers import (
    EscaneoSerializer,
    PersonaDentroSerializer,
    RegistroAccesoSerializer,
    ResultadoEscaneoSerializer,
)


def resultado_escaneo(v, registro, request=None):
    cert = v.certificacion
    persona = v.persona
    foto = None
    if persona and persona.foto and request:
        foto = request.build_absolute_uri(persona.foto.url)
    return {
        "permitido": registro.resultado == RegistroAcceso.Resultado.PERMITIDO,
        "registro_resultado": registro.resultado,
        "tipo": registro.tipo,
        "motivo": v.motivo,
        "mensaje": v.mensaje,
        "persona": (
            {
                "id": persona.id,
                "nombre_completo": persona.nombre_completo,
                "curp": persona.curp,
                "empresa": str(persona.empresa),
                "puesto": persona.puesto,
                "foto": foto,
            }
            if persona
            else None
        ),
        "curso": cert.curso.nombre if cert else None,
        "folio": cert.folio if cert else None,
        "vence": cert.vence if cert else None,
        "registro": registro.pk,
    }


class EscanearView(APIView):
    """Caseta: valida el QR y registra la entrada o salida."""

    permission_classes = [EsGuardia]
    throttle_classes = [CasetaThrottle]

    @extend_schema(request=EscaneoSerializer, responses=ResultadoEscaneoSerializer)
    def post(self, request):
        s = EscaneoSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        v, registro = services.registrar(
            d["qr"], request.user, tipo=d.get("tipo", ""), caseta=d.get("caseta", ""),
            observaciones=d.get("observaciones", ""),
        )
        return Response(resultado_escaneo(v, registro, request))


class BitacoraView(generics.ListAPIView):
    permission_classes = [EsGuardia]
    serializer_class = RegistroAccesoSerializer

    def get_queryset(self):
        return RegistroAcceso.objects.select_related("persona__empresa", "guardia")


class PersonasDentroView(generics.ListAPIView):
    """Pase de lista: personal de proveedores dentro de la mina ahora mismo."""

    permission_classes = [EsGuardia]
    serializer_class = PersonaDentroSerializer
    pagination_class = None

    def get_queryset(self):
        return services.personas_dentro()
