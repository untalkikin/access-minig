"""Envio de correos HTML con texto alterno e imagenes embebidas (CID)."""

import logging
from email.mime.image import MIMEImage

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from .models import ConfiguracionMina

logger = logging.getLogger(__name__)


def enviar_correo(asunto, destinatarios, plantilla, contexto=None, imagenes=None):
    """Envia `plantilla` (HTML) a `destinatarios`.

    `imagenes` es un dict {cid: bytes_png}; en la plantilla se usan como
    <img src="cid:qr">. Se envia al confirmar la transaccion para no mandar
    correos de operaciones que despues se revierten.
    """
    contexto = {"mina": ConfiguracionMina.actual(), "site_url": settings.SITE_URL, **(contexto or {})}
    html = render_to_string(plantilla, contexto)
    mensaje = EmailMultiAlternatives(
        subject=asunto,
        body=strip_tags(html),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=list(destinatarios),
    )
    mensaje.attach_alternative(html, "text/html")
    for cid, contenido in (imagenes or {}).items():
        imagen = MIMEImage(contenido)
        imagen.add_header("Content-ID", f"<{cid}>")
        imagen.add_header("Content-Disposition", "inline", filename=f"{cid}.png")
        mensaje.attach(imagen)

    def _enviar():
        try:
            mensaje.send()
        except Exception:  # el correo nunca debe tumbar la operacion
            logger.exception("No se pudo enviar el correo '%s' a %s", asunto, destinatarios)

    transaction.on_commit(_enviar)
