"""Validacion del QR en caseta y bitacora de entradas/salidas."""

from dataclasses import dataclass
from typing import Optional

from django.db import transaction
from django.db.models import OuterRef, Subquery

from capacitacion import qr
from capacitacion.models import Certificacion
from proveedores.models import Persona

from .models import RegistroAcceso

MOTIVOS = {
    "qr_invalido": "El codigo QR no es valido o fue alterado.",
    "qr_reemplazado": "Este QR fue reemplazado por uno nuevo.",
    "revocada": "La certificacion fue revocada.",
    "vencida": "La certificacion esta vencida; debe renovar la capacitacion.",
    "persona_inactiva": "La persona fue dada de baja por su empresa.",
    "empresa_no_aprobada": "La empresa proveedora no esta aprobada o fue suspendida.",
}


@dataclass
class Verificacion:
    permitido: bool
    motivo: str = ""
    certificacion: Optional[Certificacion] = None

    @property
    def persona(self):
        return self.certificacion.persona if self.certificacion else None

    @property
    def mensaje(self):
        return MOTIVOS.get(self.motivo, "Acceso permitido.")


def verificar(contenido_qr: str) -> Verificacion:
    datos = qr.leer(contenido_qr)
    if datos is None:
        return Verificacion(False, "qr_invalido")
    cert_id, nonce = datos
    cert = (
        Certificacion.objects.select_related("persona__empresa", "persona__usuario", "curso")
        .filter(pk=cert_id)
        .first()
    )
    if cert is None:
        return Verificacion(False, "qr_invalido")
    if cert.nonce != nonce:
        return Verificacion(False, "qr_reemplazado", cert)
    estado = cert.estado()
    if estado == Certificacion.Estado.REVOCADA:
        return Verificacion(False, "revocada", cert)
    if estado == Certificacion.Estado.VENCIDA:
        return Verificacion(False, "vencida", cert)
    persona = cert.persona
    if not persona.activo or not persona.usuario.is_active:
        return Verificacion(False, "persona_inactiva", cert)
    if not persona.empresa.aprobada:
        return Verificacion(False, "empresa_no_aprobada", cert)
    return Verificacion(True, "", cert)


def ultimo_registro(persona):
    return (
        RegistroAcceso.objects.filter(persona=persona, resultado=RegistroAcceso.Resultado.PERMITIDO)
        .order_by("-momento")
        .first()
    )


@transaction.atomic
def registrar(contenido_qr: str, guardia, *, tipo: str = "", caseta: str = "", observaciones: str = ""):
    """Verifica el QR y deja constancia en la bitacora.

    Si no se indica `tipo`, se deduce: si su ultimo movimiento fue una
    entrada, ahora es salida; si no, entrada. Asi el guardia solo escanea.
    La salida se permite aunque el QR ya no sea valido (nadie se queda
    encerrado), pero queda marcada.
    """
    v = verificar(contenido_qr)
    persona = v.persona
    if persona is not None:
        Persona.objects.select_for_update().filter(pk=persona.pk).first()  # serializa escaneos dobles

    if not tipo:
        ultimo = ultimo_registro(persona) if persona else None
        tipo = (
            RegistroAcceso.Tipo.SALIDA
            if ultimo and ultimo.tipo == RegistroAcceso.Tipo.ENTRADA
            else RegistroAcceso.Tipo.ENTRADA
        )

    permitido = v.permitido or (tipo == RegistroAcceso.Tipo.SALIDA and persona is not None)
    registro = RegistroAcceso.objects.create(
        persona=persona,
        certificacion=v.certificacion,
        tipo=tipo,
        resultado=RegistroAcceso.Resultado.PERMITIDO if permitido else RegistroAcceso.Resultado.DENEGADO,
        motivo=v.motivo,
        guardia=guardia,
        caseta=caseta,
        observaciones=observaciones,
    )
    return v, registro


def personas_dentro():
    """Quienes registraron entrada y aun no salen: el pase de lista para
    una evacuacion o emergencia."""
    ultimo_tipo = Subquery(
        RegistroAcceso.objects.filter(persona=OuterRef("pk"), resultado=RegistroAcceso.Resultado.PERMITIDO)
        .order_by("-momento")
        .values("tipo")[:1]
    )
    ultimo_momento = Subquery(
        RegistroAcceso.objects.filter(persona=OuterRef("pk"), resultado=RegistroAcceso.Resultado.PERMITIDO)
        .order_by("-momento")
        .values("momento")[:1]
    )
    return (
        Persona.objects.annotate(ultimo_tipo=ultimo_tipo, desde=ultimo_momento)
        .filter(ultimo_tipo=RegistroAcceso.Tipo.ENTRADA)
        .select_related("empresa")
        .order_by("desde")
    )

