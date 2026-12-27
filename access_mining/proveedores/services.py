"""Reglas de negocio de empresas proveedoras y su personal.

Las vistas web y la API llaman a estas funciones; ninguna de las dos
contiene logica de negocio propia. Asi la app movil y la web se
comportan igual.
"""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from bases.correo import enviar_correo
from bases.excepciones import ReglaNegocioError
from bases.models import ConfiguracionMina
from cuentas.services import enviar_activacion

from .curp import normalizar_curp, validar_curp
from .models import EmpresaProveedora, Persona

Usuario = get_user_model()


@transaction.atomic
def registrar_empresa(*, empresa: dict, responsable: dict, password: str) -> EmpresaProveedora:
    """Alta publica de una empresa; queda pendiente de aprobacion."""
    email = responsable["email"].strip().lower()
    if Usuario.objects.filter(email=email).exists():
        raise ReglaNegocioError("Ya existe una cuenta con ese correo.", {"email": "Correo ya registrado."})
    rfc = empresa["rfc"].strip().upper()
    if EmpresaProveedora.objects.filter(rfc=rfc).exists():
        raise ReglaNegocioError("Esa empresa ya esta registrada.", {"rfc": "RFC ya registrado."})

    usuario = Usuario.objects.create_user(
        email=email,
        password=password,
        first_name=responsable["nombre"],
        last_name=responsable.get("apellidos", ""),
        telefono=responsable.get("telefono", ""),
        rol=Usuario.Rol.RESPONSABLE,
    )
    obj = EmpresaProveedora.objects.create(responsable=usuario, **{**empresa, "rfc": rfc})

    enviar_correo(
        "Recibimos tu solicitud de registro como proveedor",
        [usuario.email],
        "proveedores/correo_solicitud_recibida.html",
        {"empresa": obj},
    )
    contacto_mina = ConfiguracionMina.actual().email_contacto
    if contacto_mina:
        enviar_correo(
            f"Nueva empresa proveedora por aprobar: {obj}",
            [contacto_mina],
            "proveedores/correo_nueva_solicitud.html",
            {"empresa": obj},
        )
    return obj


@transaction.atomic
def cambiar_estado_empresa(empresa: EmpresaProveedora, estado: str, revisor, motivo: str = ""):
    if estado not in EmpresaProveedora.Estado.values:
        raise ReglaNegocioError("Estado invalido.")
    if estado in (EmpresaProveedora.Estado.RECHAZADA, EmpresaProveedora.Estado.SUSPENDIDA) and not motivo:
        raise ReglaNegocioError("Indica el motivo.", {"motivo": "Obligatorio para rechazar o suspender."})
    empresa.estado = estado
    empresa.motivo_estado = motivo
    empresa.fecha_revision = timezone.now()
    empresa.revisado_por = revisor
    empresa.save()
    enviar_correo(
        f"Tu registro como proveedor: {empresa.get_estado_display()}",
        [empresa.responsable.email],
        "proveedores/correo_estado_empresa.html",
        {"empresa": empresa},
    )
    return empresa


def _exigir_empresa_aprobada(empresa):
    if not empresa.aprobada:
        raise ReglaNegocioError(
            "Tu empresa aun no esta aprobada por la mina; no puedes registrar personal.",
            codigo="empresa_no_aprobada",
        )


def comprobar_curp(datos: dict):
    """Lanza ReglaNegocioError con los campos que no coinciden."""
    resultado = validar_curp(
        datos["curp"],
        nombre=datos["nombre"],
        apellido_paterno=datos["apellido_paterno"],
        apellido_materno=datos.get("apellido_materno", ""),
        fecha_nacimiento=datos["fecha_nacimiento"],
        sexo=datos["sexo"],
        entidad_nacimiento=datos["entidad_nacimiento"],
    )
    if not resultado.valida:
        raise ReglaNegocioError("Los datos no coinciden con la CURP.", resultado.errores, codigo="curp_invalida")
    return resultado.curp


@transaction.atomic
def alta_trabajador(empresa: EmpresaProveedora, datos: dict) -> Persona:
    """Da de alta a una persona de la empresa y le manda su activacion.

    Si el correo es el del propio responsable, se le liga a el (el
    responsable tambien puede entrar a la mina y capacitarse).
    """
    _exigir_empresa_aprobada(empresa)
    datos = {**datos, "curp": normalizar_curp(datos["curp"]), "email": datos["email"].strip().lower()}
    if not datos.get("foto"):
        datos.pop("foto", None)
    comprobar_curp(datos)

    existente = Persona.objects.filter(curp=datos["curp"]).select_related("empresa").first()
    if existente:
        raise ReglaNegocioError(
            "Esta persona ya esta registrada"
            + (" en tu empresa." if existente.empresa_id == empresa.id else " con otra empresa proveedora."),
            {"curp": "CURP ya registrada."},
        )

    usuario = Usuario.objects.filter(email=datos["email"]).first()
    nuevo_usuario = usuario is None
    if usuario is not None and usuario.pk != empresa.responsable_id:
        raise ReglaNegocioError("Ese correo ya pertenece a otra cuenta.", {"email": "Correo ya registrado."})
    if nuevo_usuario:
        usuario = Usuario.objects.create_user(
            email=datos["email"],
            first_name=datos["nombre"],
            last_name=f"{datos['apellido_paterno']} {datos.get('apellido_materno', '')}".strip(),
            telefono=datos.get("telefono", ""),
            rol=Usuario.Rol.TRABAJADOR,
        )

    persona = Persona.objects.create(empresa=empresa, usuario=usuario, **datos)
    if nuevo_usuario:
        enviar_activacion(usuario)
    return persona


@transaction.atomic
def actualizar_trabajador(persona: Persona, datos: dict) -> Persona:
    """Solo datos de contacto/puesto; los datos de identidad (CURP y los
    que la componen) no se editan: si estan mal, se da de baja y se
    registra de nuevo, para no alterar evidencia de capacitaciones."""
    for campo in ("telefono", "puesto", "foto"):
        if campo in datos:
            setattr(persona, campo, datos[campo])
    persona.save()
    return persona


@transaction.atomic
def baja_trabajador(persona: Persona):
    persona.activo = False
    persona.save(update_fields=["activo", "modificado", "modificado_por"])
    usuario = persona.usuario
    if usuario.es_trabajador:
        usuario.is_active = False
        usuario.save(update_fields=["is_active"])
    # Sus certificaciones dejan de valer en caseta (ver acceso.services).
