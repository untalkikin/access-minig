from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from .middleware import usuario_actual


class ClaseModelo(models.Model):
    """Base abstracta con auditoria: quien y cuando creo/modifico.

    `activo` permite baja logica: en este dominio no se borran registros
    de personas ni capacitaciones porque son evidencia ante una auditoria
    de seguridad (STPS / NOM-023-STPS).
    """

    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)
    modificado = models.DateTimeField(auto_now=True)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="%(app_label)s_%(class)s_creados",
    )
    modificado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="+",
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        usuario = usuario_actual()
        if usuario is not None:
            if self._state.adding and self.creado_por_id is None:
                self.creado_por = usuario
            self.modificado_por = usuario
        super().save(*args, **kwargs)


class ConfiguracionMina(models.Model):
    """Datos de la mina de esta instalacion (registro unico)."""

    nombre = models.CharField(max_length=150, default="Mina")
    razon_social = models.CharField(max_length=200, blank=True)
    direccion = models.CharField(max_length=250, blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    email_contacto = models.EmailField(blank=True)
    logo = models.ImageField(upload_to="mina/", blank=True)
    mensaje_correo = models.TextField(
        blank=True,
        help_text="Texto adicional que se agrega al correo con el codigo QR "
        "(ej. horario de caseta, equipo de proteccion obligatorio).",
    )

    class Meta:
        verbose_name = "configuracion de la mina"
        verbose_name_plural = "configuracion de la mina"

    def __str__(self):
        return self.nombre

    def clean(self):
        if ConfiguracionMina.objects.exclude(pk=self.pk).exists():
            raise ValidationError("Solo puede existir una configuracion de mina.")

    @classmethod
    def actual(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
