"""Flujo de capacitacion: inscribirse -> ver video -> examen -> certificacion."""

import random
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from bases.correo import enviar_correo
from bases.excepciones import ReglaNegocioError

from . import qr
from .models import Certificacion, Curso, Inscripcion, Intento, Opcion, Pregunta

# El navegador manda un "latido" cada ~10 s mientras el video se reproduce.
# Por latido se acreditan como maximo los segundos reales transcurridos
# (tope LATIDO_MAX_SEGUNDOS) con una pequena tolerancia. Asi, adelantar el
# video o dejarlo en pausa y saltar al final no cuenta como visto.
LATIDO_MAX_SEGUNDOS = 30
TOLERANCIA_FACTOR = 1.10
TOLERANCIA_SEGUNDOS = 3


def cursos_disponibles():
    return (
        Curso.objects.filter(activo=True)
        .annotate(num_preguntas=Count("preguntas", filter=Q(preguntas__activo=True)))
        .filter(num_preguntas__gt=0)
    )


def _exigir_persona_habilitada(persona):
    if not persona.activo or not persona.empresa.aprobada:
        raise ReglaNegocioError(
            "Tu registro o el de tu empresa no esta activo. Contacta a tu empresa.",
            codigo="persona_inhabilitada",
        )


@transaction.atomic
def inscribir(persona, curso, *, por_empresa=False) -> Inscripcion:
    _exigir_persona_habilitada(persona)
    if not cursos_disponibles().filter(pk=curso.pk).exists():
        raise ReglaNegocioError("Ese curso no esta disponible.", codigo="curso_no_disponible")
    inscripcion, creada = Inscripcion.objects.get_or_create(
        persona=persona, curso=curso, defaults={"asignada_por_empresa": por_empresa}
    )
    if not creada and por_empresa and not inscripcion.asignada_por_empresa:
        inscripcion.asignada_por_empresa = True
        inscripcion.save(update_fields=["asignada_por_empresa", "modificado"])
    return inscripcion


@transaction.atomic
def renovar(inscripcion: Inscripcion) -> Inscripcion:
    """Reinicia el ciclo para volver a certificarse (p.ej. por vencimiento)."""
    inscripcion = Inscripcion.objects.select_for_update().get(pk=inscripcion.pk)
    if inscripcion.estado != Inscripcion.Estado.APROBADA:
        raise ReglaNegocioError("Solo se puede renovar un curso ya aprobado.")
    _reiniciar_video(inscripcion)
    inscripcion.save()
    return inscripcion


def _reiniciar_video(inscripcion):
    inscripcion.estado = Inscripcion.Estado.VIDEO
    inscripcion.segundos_vistos = 0
    inscripcion.ultimo_latido = None
    inscripcion.video_completado_en = None
    inscripcion.intentos_usados = 0


@transaction.atomic
def registrar_avance(inscripcion: Inscripcion, posicion: float, ahora=None) -> Inscripcion:
    """Acredita avance del video segun el tiempo real transcurrido."""
    ahora = ahora or timezone.now()
    inscripcion = (
        Inscripcion.objects.select_for_update().select_related("curso").get(pk=inscripcion.pk)
    )
    if inscripcion.estado != Inscripcion.Estado.VIDEO:
        return inscripcion

    curso = inscripcion.curso
    posicion = max(0, min(int(posicion), curso.duracion_segundos))

    if inscripcion.ultimo_latido is None:
        transcurrido = 0
    else:
        transcurrido = (ahora - inscripcion.ultimo_latido).total_seconds()
    transcurrido = max(0, min(transcurrido, LATIDO_MAX_SEGUNDOS))
    maximo_acreditable = (
        inscripcion.segundos_vistos + transcurrido * TOLERANCIA_FACTOR + TOLERANCIA_SEGUNDOS
    )

    if posicion > inscripcion.segundos_vistos:
        inscripcion.segundos_vistos = int(min(posicion, maximo_acreditable))
    inscripcion.ultimo_latido = ahora

    if inscripcion.segundos_vistos >= curso.segundos_requeridos:
        inscripcion.estado = Inscripcion.Estado.EXAMEN
        inscripcion.video_completado_en = ahora
    inscripcion.save()
    return inscripcion


def intentos_restantes(inscripcion):
    maximo = inscripcion.curso.intentos_maximos
    return None if maximo == 0 else max(0, maximo - inscripcion.intentos_usados)


@transaction.atomic
def iniciar_examen(inscripcion: Inscripcion) -> Intento:
    """Regresa el intento abierto o crea uno con preguntas al azar."""
    inscripcion = (
        Inscripcion.objects.select_for_update().select_related("curso", "persona__empresa").get(pk=inscripcion.pk)
    )
    _exigir_persona_habilitada(inscripcion.persona)
    if inscripcion.estado == Inscripcion.Estado.VIDEO:
        raise ReglaNegocioError("Primero termina de ver el video.", codigo="video_incompleto")
    if inscripcion.estado == Inscripcion.Estado.APROBADA:
        raise ReglaNegocioError("Ya aprobaste este curso.", codigo="ya_aprobado")

    abierto = inscripcion.intentos.filter(terminado__isnull=True).first()
    if abierto:
        return abierto

    curso = inscripcion.curso
    preguntas = list(
        Pregunta.objects.filter(curso=curso, activo=True)
        .annotate(n=Count("opciones"))
        .filter(n__gte=2)
        .prefetch_related("opciones")
    )
    if not preguntas:
        raise ReglaNegocioError("El examen de este curso aun no tiene preguntas.")
    random.shuffle(preguntas)
    if curso.preguntas_por_examen:
        preguntas = preguntas[: curso.preguntas_por_examen]

    estructura = []
    for p in preguntas:
        opciones = [o.pk for o in p.opciones.all()]
        random.shuffle(opciones)
        estructura.append({"pregunta": p.pk, "opciones": opciones})
    return Intento.objects.create(inscripcion=inscripcion, estructura=estructura, total=len(estructura))


def preguntas_de_intento(intento: Intento):
    """Preguntas y opciones en el orden del intento, SIN indicar la correcta."""
    ids_preguntas = [e["pregunta"] for e in intento.estructura]
    preguntas = Pregunta.objects.in_bulk(ids_preguntas)
    opciones = Opcion.objects.in_bulk([o for e in intento.estructura for o in e["opciones"]])
    return [
        {
            "id": e["pregunta"],
            "texto": preguntas[e["pregunta"]].texto,
            "opciones": [{"id": o, "texto": opciones[o].texto} for o in e["opciones"] if o in opciones],
        }
        for e in intento.estructura
        if e["pregunta"] in preguntas
    ]


@transaction.atomic
def calificar(intento: Intento, respuestas: dict) -> Intento:
    """Califica en el servidor. `respuestas` = {pregunta_id: opcion_id}."""
    intento = Intento.objects.select_for_update().select_related("inscripcion__curso").get(pk=intento.pk)
    if not intento.abierto:
        raise ReglaNegocioError("Este examen ya fue calificado.", codigo="intento_cerrado")

    respuestas = {str(k): int(v) for k, v in (respuestas or {}).items()}
    faltantes = [e["pregunta"] for e in intento.estructura if str(e["pregunta"]) not in respuestas]
    if faltantes:
        raise ReglaNegocioError(
            "Responde todas las preguntas.", {"respuestas": f"Faltan {len(faltantes)} preguntas."},
            codigo="respuestas_incompletas",
        )

    validas = {e["pregunta"]: set(e["opciones"]) for e in intento.estructura}
    correctas = set(
        Opcion.objects.filter(pregunta_id__in=validas.keys(), es_correcta=True).values_list("id", flat=True)
    )
    aciertos = 0
    for pregunta_id, opciones in validas.items():
        elegida = respuestas[str(pregunta_id)]
        if elegida in opciones and elegida in correctas:
            aciertos += 1

    curso = intento.inscripcion.curso
    calificacion = (Decimal(aciertos * 100) / Decimal(intento.total or 1)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    intento.respuestas = respuestas
    intento.aciertos = aciertos
    intento.calificacion = calificacion
    intento.aprobado = calificacion >= curso.calificacion_minima
    intento.terminado = timezone.now()
    intento.save()

    inscripcion = Inscripcion.objects.select_for_update().get(pk=intento.inscripcion_id)
    inscripcion.intentos_usados += 1
    if intento.aprobado:
        inscripcion.estado = Inscripcion.Estado.APROBADA
        inscripcion.save()
        emitir_certificacion(intento)
    else:
        if curso.intentos_maximos and inscripcion.intentos_usados >= curso.intentos_maximos:
            _reiniciar_video(inscripcion)  # agoto intentos: debe ver el video otra vez
        inscripcion.save()
    return intento


def emitir_certificacion(intento: Intento) -> Certificacion:
    inscripcion = intento.inscripcion
    curso = inscripcion.curso
    hoy = timezone.localdate()
    cert = Certificacion.objects.create(
        persona=inscripcion.persona,
        curso=curso,
        intento=intento,
        folio=f"TMP-{qr.nuevo_nonce()[:15]}",
        nonce=qr.nuevo_nonce(),
        calificacion=intento.calificacion,
        vence=hoy + timedelta(days=curso.vigencia_dias),
    )
    # El folio sale del id: unico sin carreras entre aprobaciones simultaneas.
    cert.folio = f"AM-{hoy.year}-{cert.pk:06d}"
    cert.save(update_fields=["folio"])
    enviar_certificacion(cert)
    return cert


def enviar_certificacion(cert: Certificacion):
    enviar_correo(
        f"Aprobaste: {cert.curso} - tu pase de acceso",
        [cert.persona.email],
        "capacitacion/correo_certificacion.html",
        {"cert": cert},
        imagenes={"qr": qr.png(qr.contenido(cert))},
    )


@transaction.atomic
def reenviar_certificacion(cert: Certificacion, *, rotar=False):
    """Reenvia el QR. Con rotar=True genera uno nuevo e invalida el anterior
    (p.ej. si la persona reporta que alguien mas tiene su QR)."""
    if not cert.vigente:
        raise ReglaNegocioError("La certificacion no esta vigente.", codigo="certificacion_no_vigente")
    if rotar:
        cert.nonce = qr.nuevo_nonce()
        cert.save(update_fields=["nonce"])
    enviar_certificacion(cert)
    return cert


@transaction.atomic
def revocar_certificacion(cert: Certificacion, usuario, motivo: str):
    if not motivo:
        raise ReglaNegocioError("Indica el motivo.", {"motivo": "Obligatorio."})
    cert.revocada = True
    cert.motivo_revocacion = motivo
    cert.revocada_por = usuario
    cert.save(update_fields=["revocada", "motivo_revocacion", "revocada_por"])
    return cert
