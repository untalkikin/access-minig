"""Guarda el request en curso para saber quien crea/modifica cada registro.

Usa contextvars (seguro con hilos y con async). El usuario se lee al
momento de guardar, no al entrar el request: asi tambien funciona con
JWT, donde DRF autentica dentro de la vista y no en el middleware.
"""

from contextvars import ContextVar

_request_actual: ContextVar = ContextVar("request_actual", default=None)


def usuario_actual():
    request = _request_actual.get()
    if request is None:
        return None
    usuario = getattr(request, "user", None)
    if usuario is not None and usuario.is_authenticated:
        return usuario
    return None


class UsuarioActualMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _request_actual.set(request)
        try:
            return self.get_response(request)
        finally:
            _request_actual.reset(token)
