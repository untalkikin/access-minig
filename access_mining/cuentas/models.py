from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def _crear(self, email, password, **extra):
        if not email:
            raise ValueError("El correo es obligatorio")
        email = self.normalize_email(email).lower()
        usuario = self.model(email=email, **extra)
        if password:
            usuario.set_password(password)
        else:
            usuario.set_unusable_password()
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._crear(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, rol=Usuario.Rol.ADMIN_MINA)
        return self._crear(email, password, **extra)


class Usuario(AbstractUser):
    """Usuario del sistema; inicia sesion con su correo."""

    class Rol(models.TextChoices):
        ADMIN_MINA = "ADMIN", "Administrador de la mina"
        RESPONSABLE = "RESPONSABLE", "Responsable de empresa proveedora"
        TRABAJADOR = "TRABAJADOR", "Trabajador / visitante"
        GUARDIA = "GUARDIA", "Guardia de caseta"

    username = None
    email = models.EmailField("correo electronico", unique=True)
    telefono = models.CharField(max_length=15, blank=True)
    rol = models.CharField(max_length=15, choices=Rol.choices, default=Rol.TRABAJADOR)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UsuarioManager()

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def __str__(self):
        return self.get_full_name() or self.email

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        super().save(*args, **kwargs)

    @property
    def es_admin_mina(self):
        return self.is_superuser or self.rol == self.Rol.ADMIN_MINA

    @property
    def es_responsable(self):
        return self.rol == self.Rol.RESPONSABLE

    @property
    def es_trabajador(self):
        return self.rol == self.Rol.TRABAJADOR

    @property
    def es_guardia(self):
        return self.rol == self.Rol.GUARDIA
