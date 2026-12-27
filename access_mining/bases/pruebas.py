"""Fabricas de datos para las pruebas (no se usa en produccion)."""

import itertools
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from capacitacion.models import Curso, Opcion, Pregunta
from proveedores.curp import digito_verificador, iniciales_esperadas
from proveedores.models import EmpresaProveedora, Persona

Usuario = get_user_model()
_seq = itertools.count(1)


def curp_para(nombre, paterno, materno, nacimiento: date, sexo="H", entidad="JC", homoclave=None):
    """Arma una CURP coherente con los datos (para personas ficticias)."""
    ini, cons = iniciales_esperadas(nombre, paterno, materno)
    homoclave = homoclave or ("A" if nacimiento.year >= 2000 else "0")
    base = f"{ini}{nacimiento:%y%m%d}{sexo}{entidad}{cons}{homoclave}"
    return base + digito_verificador(base)


def usuario(rol=Usuario.Rol.TRABAJADOR, **extra):
    n = next(_seq)
    extra.setdefault("email", f"u{n}@ejemplo.com")
    return Usuario.objects.create_user(password="Clave-Segura-123", rol=rol, **extra)


def empresa(estado=EmpresaProveedora.Estado.APROBADA, **extra):
    n = next(_seq)
    resp = usuario(Usuario.Rol.RESPONSABLE)
    datos = dict(
        razon_social=f"Aguas del Norte {n}", rfc=f"ADN{n:06d}AB1"[:12], giro="Suministro de agua",
        telefono="5512345678", email=f"empresa{n}@ejemplo.com", responsable=resp, estado=estado,
    )
    datos.update(extra)
    return EmpresaProveedora.objects.create(**datos)


def persona(emp=None, **extra):
    emp = emp or empresa()
    n = next(_seq)
    nacimiento = extra.pop("fecha_nacimiento", date(1990, 1, (n % 28) + 1))
    nombre = extra.pop("nombre", "Juan")
    paterno = extra.pop("apellido_paterno", f"Perez{chr(65 + n % 26)}")
    materno = extra.pop("apellido_materno", "Lopez")
    u = extra.pop("usuario", None) or usuario(Usuario.Rol.TRABAJADOR)
    return Persona.objects.create(
        empresa=emp, usuario=u, nombre=nombre, apellido_paterno=paterno, apellido_materno=materno,
        fecha_nacimiento=nacimiento, sexo="H", entidad_nacimiento="JC",
        curp=curp_para(nombre, paterno, materno, nacimiento, homoclave=str(n % 10)),
        telefono="5511112222", email=u.email, **extra,
    )


def curso(preguntas=4, **extra):
    n = next(_seq)
    datos = dict(
        nombre=f"Induccion de seguridad {n}", duracion_segundos=600, calificacion_minima=75,
        intentos_maximos=2, vigencia_dias=365,
        video=SimpleUploadedFile("induccion.mp4", b"\x00\x00\x00\x18ftypmp42", content_type="video/mp4"),
    )
    datos.update(extra)
    c = Curso.objects.create(**datos)
    for i in range(preguntas):
        p = Pregunta.objects.create(curso=c, texto=f"Pregunta {i + 1}", orden=i)
        Opcion.objects.create(pregunta=p, texto="Correcta", es_correcta=True)
        Opcion.objects.create(pregunta=p, texto="Incorrecta A")
        Opcion.objects.create(pregunta=p, texto="Incorrecta B")
    return c


def respuestas(intento, correctas=None):
    """{pregunta: opcion}; las primeras `correctas` bien y el resto mal."""
    salida = {}
    for i, e in enumerate(intento.estructura):
        ops = Opcion.objects.filter(pk__in=e["opciones"])
        bien = correctas is None or i < correctas
        salida[str(e["pregunta"])] = ops.get(es_correcta=bien).pk if bien else ops.filter(es_correcta=False).first().pk
    return salida
