from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from bases.excepciones import ReglaNegocioError


def manejador_excepciones(exc, context):
    """Respuestas de error con forma uniforme para los clientes (web y movil):

    {"detail": "mensaje legible", "codigo": "curp_invalida", "errores": {campo: msg}}
    """
    if isinstance(exc, ReglaNegocioError):
        return Response(
            {"detail": exc.mensaje, "codigo": exc.codigo, "errores": exc.errores},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return exception_handler(exc, context)
