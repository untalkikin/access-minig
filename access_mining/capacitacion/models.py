from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from bases.models import ClaseModelo
from proveedores.models import Persona


class Curso(ClaseModelo):
    """Capacitacion de seguridad: un video + un examen de opcion multiple."""

    nombre = models.CharField(max_length=150, unique=True)
    descripcion = models.TextField(blank=True)
    dirigido_a = models.CharField(
        max_length=200, blank=True, help_text="Ej. proveedores de suministro, mecanicos externos, visitas tecnicas."
    )
    video = models.FileField(
        upload_to="cursos/videos/",
        validators=[FileExtensionValidator(["mp4", "webm"])],
        help_text="MP4 (H.264) recomendado para que se vea en cualquier celular.",
    )
    miniatura = models.ImageField(upload_to="cursos/miniaturas/", blank=True)
    duracion_segundos = models.PositiveIntegerField(
        help_text="Duracion real del video en segundos (1 hora = 3600). Se usa para validar que lo vieron completo."
    )
    porcentaje_video_requerido = models.PositiveSmallIntegerField(
        default=95, validators=[MinValueValidator(50), MaxValueValidator(100)],
        help_text="Porcentaje del video que deben ver antes de poder presentar el examen.",
    )
    calificacion_minima = models.PositiveSmallIntegerField(
        default=80, validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text="Calificacion minima aprobatoria (0-100).",
    )
    preguntas_por_examen = models.PositiveSmallIntegerField(
        default=0, help_text="Cuantas preguntas al azar se aplican. 0 = todas."
    )
    intentos_maximos = models.PositiveSmallIntegerField(
        default=3, help_text="Intentos antes de tener que volver a ver el video. 0 = sin limite."
    )
    vigencia_dias = models.PositiveIntegerField(
        default=365, help_text="Dias que dura vigente la certificacion (y su codigo QR)."
    )
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("orden", "nombre")

    def __str__(self):
        return self.nombre

    @property
    def segundos_requeridos(self):
        return int(self.duracion_segundos * self.porcentaje_video_requerido / 100)


class Pregunta(ClaseModelo):
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE, related_name="preguntas")
    texto = models.TextField()
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("orden", "id")

    def __str__(self):
        return self.texto[:80]


class Opcion(models.Model):
    pregunta = models.ForeignKey(Pregunta, on_delete=models.CASCADE, related_name="opciones")
    texto = models.CharField(max_length=300)
    es_correcta = models.BooleanField(default=False)

    class Meta:
        verbose_name = "opcion"
        verbose_name_plural = "opciones"

    def __str__(self):
        return self.texto


class Inscripcion(ClaseModelo):
    """Avance de una persona en un curso (una fila por persona y curso).

    El historial queda en Intento y Certificacion; esta fila solo guarda
    el estado actual del ciclo: ver video -> examen -> aprobado.
    """

    class Estado(models.TextChoices):
        VIDEO = "VIDEO", "Viendo el video"
        EXAMEN = "EXAMEN", "Listo para examen"
        APROBADA = "APROBADA", "Aprobada"

    persona = models.ForeignKey(Persona, on_delete=models.PROTECT, related_name="inscripciones")
    curso = models.ForeignKey(Curso, on_delete=models.PROTECT, related_name="inscripciones")
    asignada_por_empresa = models.BooleanField(
        default=False, help_text="La empresa le indico tomar este curso."
    )
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.VIDEO)
    segundos_vistos = models.PositiveIntegerField(
        default=0, help_text="Hasta donde se le acredita haber visto el video, validado por el servidor."
    )
    ultimo_latido = models.DateTimeField(null=True, blank=True)
    video_completado_en = models.DateTimeField(null=True, blank=True)
    intentos_usados = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "inscripcion"
        verbose_name_plural = "inscripciones"
        constraints = [models.UniqueConstraint(fields=["persona", "curso"], name="inscripcion_unica")]

    def __str__(self):
        return f"{self.persona} - {self.curso}"

    @property
    def porcentaje_visto(self):
        if not self.curso.duracion_segundos:
            return 0
        return min(100, round(self.segundos_vistos * 100 / self.curso.duracion_segundos))


class Intento(models.Model):
    """Un examen presentado. Las preguntas y el orden de las opciones se
    fijan al iniciar, asi no cambian si recargan la pagina y se califica
    exactamente lo que se mostro."""

    inscripcion = models.ForeignKey(Inscripcion, on_delete=models.PROTECT, related_name="intentos")
    estructura = models.JSONField(help_text="[{pregunta: id, opciones: [ids en orden mostrado]}]")
    respuestas = models.JSONField(default=dict, blank=True, help_text="{pregunta_id: opcion_id}")
    iniciado = models.DateTimeField(auto_now_add=True)
    terminado = models.DateTimeField(null=True, blank=True)
    aciertos = models.PositiveSmallIntegerField(default=0)
    total = models.PositiveSmallIntegerField(default=0)
    calificacion = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    aprobado = models.BooleanField(default=False)

    class Meta:
        ordering = ("-iniciado",)

    def __str__(self):
        return f"Intento {self.pk} de {self.inscripcion}"

    @property
    def abierto(self):
        return self.terminado is None


class Certificacion(models.Model):
    """Constancia de que la persona aprobo un curso. Su QR es el pase de
    entrada a la mina mientras este vigente."""

    persona = models.ForeignKey(Persona, on_delete=models.PROTECT, related_name="certificaciones")
    curso = models.ForeignKey(Curso, on_delete=models.PROTECT, related_name="certificaciones")
    intento = models.OneToOneField(Intento, on_delete=models.PROTECT, related_name="certificacion")
    folio = models.CharField(max_length=20, unique=True, editable=False)
    # Parte aleatoria del QR. Cambiarla invalida el QR anterior (reenvio o revocacion).
    nonce = models.CharField(max_length=32, editable=False)
    calificacion = models.DecimalField(max_digits=5, decimal_places=2)
    emitida = models.DateTimeField(auto_now_add=True)
    vence = models.DateField()
    revocada = models.BooleanField(default=False)
    motivo_revocacion = models.TextField(blank=True)
    revocada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Estado(models.TextChoices):
        VIGENTE = "VIGENTE", "Vigente"
        VENCIDA = "VENCIDA", "Vencida"
        REVOCADA = "REVOCADA", "Revocada"

    class Meta:
        verbose_name = "certificacion"
        verbose_name_plural = "certificaciones"
        ordering = ("-emitida",)
        indexes = [models.Index(fields=["persona", "vence"])]

    def __str__(self):
        return f"{self.folio} - {self.persona}"

    def estado(self, hoy=None):
        if self.revocada:
            return self.Estado.REVOCADA
        if self.vence < (hoy or timezone.localdate()):
            return self.Estado.VENCIDA
        return self.Estado.VIGENTE

    @property
    def vigente(self):
        return self.estado() == self.Estado.VIGENTE
