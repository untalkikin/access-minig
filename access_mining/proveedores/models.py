import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from bases.models import ClaseModelo

from .curp import ENTIDADES, SEXOS

_RFC_MORAL = re.compile(r"^[A-ZÑ&]{3}\d{6}[A-Z\d]{3}$")
_RFC_FISICA = re.compile(r"^[A-ZÑ&]{4}\d{6}[A-Z\d]{3}$")


def validar_rfc(valor):
    valor = (valor or "").upper().strip()
    if not (_RFC_MORAL.match(valor) or _RFC_FISICA.match(valor)):
        raise ValidationError("RFC con formato invalido (12 caracteres persona moral, 13 fisica).")


class EmpresaProveedora(ClaseModelo):
    """Empresa externa que manda personal a la mina (agua, EPP, mecanicos...).

    Se registra sola desde el sitio y queda PENDIENTE hasta que la mina la
    aprueba en el admin. Solo una empresa APROBADA puede dar de alta
    trabajadores, y si se SUSPENDE, los QR de su gente dejan de ser validos
    en caseta.
    """

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de aprobacion"
        APROBADA = "APROBADA", "Aprobada"
        RECHAZADA = "RECHAZADA", "Rechazada"
        SUSPENDIDA = "SUSPENDIDA", "Suspendida"

    razon_social = models.CharField(max_length=200)
    nombre_comercial = models.CharField(max_length=150, blank=True)
    rfc = models.CharField("RFC", max_length=13, unique=True, validators=[validar_rfc])
    giro = models.CharField(
        max_length=150, help_text="Que hace en la mina: suministro de agua, EPP, mantenimiento..."
    )
    direccion = models.CharField(max_length=250, blank=True)
    telefono = models.CharField(max_length=15)
    email = models.EmailField()
    responsable = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="empresa_responsable",
    )
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    motivo_estado = models.TextField(blank=True, help_text="Motivo de rechazo o suspension.")
    fecha_revision = models.DateTimeField(null=True, blank=True)
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "empresa proveedora"
        verbose_name_plural = "empresas proveedoras"
        ordering = ("razon_social",)

    def __str__(self):
        return self.nombre_comercial or self.razon_social

    def save(self, *args, **kwargs):
        self.rfc = self.rfc.upper().strip()
        self.razon_social = self.razon_social.strip().upper()
        super().save(*args, **kwargs)

    @property
    def aprobada(self):
        return self.activo and self.estado == self.Estado.APROBADA


class Persona(ClaseModelo):
    """Persona fisica que entra a la mina y toma la capacitacion."""

    empresa = models.ForeignKey(EmpresaProveedora, on_delete=models.PROTECT, related_name="personal")
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="persona"
    )
    nombre = models.CharField(max_length=100, help_text="Tal como aparece en el acta de nacimiento.")
    apellido_paterno = models.CharField(max_length=100)
    apellido_materno = models.CharField(max_length=100, blank=True)
    curp = models.CharField("CURP", max_length=18, unique=True)
    fecha_nacimiento = models.DateField()
    sexo = models.CharField(max_length=1, choices=list(SEXOS.items()))
    entidad_nacimiento = models.CharField(
        "lugar de nacimiento", max_length=2, choices=list(ENTIDADES.items())
    )
    telefono = models.CharField(max_length=15)
    email = models.EmailField()
    puesto = models.CharField(max_length=100, blank=True, help_text="Ej. chofer, mecanico, tecnico.")
    foto = models.ImageField(
        upload_to="personas/", blank=True, help_text="Para que el guardia la compare en caseta."
    )

    class Meta:
        verbose_name = "persona"
        verbose_name_plural = "personal de proveedores"
        ordering = ("apellido_paterno", "apellido_materno", "nombre")

    def __str__(self):
        return self.nombre_completo

    @property
    def nombre_completo(self):
        return " ".join(p for p in (self.nombre, self.apellido_paterno, self.apellido_materno) if p)
