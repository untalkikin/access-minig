from django.conf import settings
from django.db import models

from capacitacion.models import Certificacion
from proveedores.models import Persona


class RegistroAcceso(models.Model):
    """Bitacora de caseta. Se guardan tambien los intentos DENEGADOS: son
    evidencia de seguridad (QR vencido, alterado, de empresa suspendida)."""

    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        SALIDA = "SALIDA", "Salida"

    class Resultado(models.TextChoices):
        PERMITIDO = "PERMITIDO", "Permitido"
        DENEGADO = "DENEGADO", "Denegado"

    persona = models.ForeignKey(
        Persona, on_delete=models.PROTECT, null=True, blank=True, related_name="accesos"
    )
    certificacion = models.ForeignKey(
        Certificacion, on_delete=models.PROTECT, null=True, blank=True, related_name="accesos"
    )
    tipo = models.CharField(max_length=7, choices=Tipo.choices)
    resultado = models.CharField(max_length=9, choices=Resultado.choices)
    motivo = models.CharField(max_length=40, blank=True, help_text="Codigo del motivo de rechazo.")
    guardia = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    caseta = models.CharField(max_length=50, blank=True)
    observaciones = models.CharField(max_length=250, blank=True)
    momento = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "registro de acceso"
        verbose_name_plural = "bitacora de accesos"
        ordering = ("-momento",)
        indexes = [models.Index(fields=["persona", "-momento"])]

    def __str__(self):
        return f"{self.get_tipo_display()} {self.persona or 'desconocido'} {self.momento:%Y-%m-%d %H:%M}"
