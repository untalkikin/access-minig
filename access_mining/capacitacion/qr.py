"""Contenido del codigo QR de una certificacion.

Formato: "AM1:<id>.<nonce>:<firma>", firmado con HMAC (SECRET_KEY).
- Sin la llave del servidor no se puede fabricar un QR valido, aunque
  alguien conozca los ids o robe una copia de la base de datos.
- La firma se revisa antes de tocar la base de datos.
- Cambiar el nonce de la certificacion invalida cualquier QR anterior.
- El QR no contiene datos personales: si se fotografia, no expone nada.
"""

import io
import secrets

import qrcode
from django.core import signing

PREFIJO = "AM1:"
_signer = signing.Signer(salt="capacitacion.certificacion.qr")


def nuevo_nonce():
    return secrets.token_urlsafe(16)


def contenido(certificacion):
    return PREFIJO + _signer.sign(f"{certificacion.pk}.{certificacion.nonce}")


def leer(texto):
    """Regresa (certificacion_id, nonce) o None si el QR no es nuestro o fue alterado."""
    texto = (texto or "").strip()
    if not texto.startswith(PREFIJO):
        return None
    try:
        valor = _signer.unsign(texto[len(PREFIJO):])
        id_, nonce = valor.split(".", 1)
        return int(id_), nonce
    except (signing.BadSignature, ValueError):
        return None


def png(texto, escala=8):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=escala, border=3)
    qr.add_data(texto)
    qr.make(fit=True)
    buffer = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buffer, format="PNG")
    return buffer.getvalue()
