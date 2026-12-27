from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from bases.correo import enviar_correo


def enlace_activacion(usuario):
    """Enlace de un solo uso para que el usuario defina su contrasena."""
    uid = urlsafe_base64_encode(force_bytes(usuario.pk))
    token = default_token_generator.make_token(usuario)
    ruta = reverse("cuentas:activar", kwargs={"uidb64": uid, "token": token})
    return f"{settings.SITE_URL}{ruta}"


def enviar_activacion(usuario):
    enviar_correo(
        asunto="Activa tu cuenta para la capacitacion de seguridad",
        destinatarios=[usuario.email],
        plantilla="cuentas/correo_activacion.html",
        contexto={"usuario": usuario, "enlace": enlace_activacion(usuario)},
    )
