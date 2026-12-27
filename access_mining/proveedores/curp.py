"""Validacion de CURP sin acceso a la API de RENAPO.

No confirma que la persona exista (eso solo lo puede hacer RENAPO), pero
si confirma que la CURP es *coherente* con los datos que la persona dio:

1. Formato oficial (18 caracteres, posiciones con su tipo correcto).
2. Digito verificador (posicion 18) con el algoritmo de RENAPO.
3. Posiciones 1-4 y 14-16 calculadas desde apellidos y nombre, aplicando
   las reglas del Instructivo Normativo (particulas, MARIA/JOSE,
   palabras altisonantes, Ñ -> X).
4. Posiciones 5-10 = fecha de nacimiento; 11 = sexo; 12-13 = entidad.
5. Posicion 17 = digito si nacio antes de 2000, letra si 2000 en adelante.

Esto detecta errores de captura y la mayoria de CURPs inventadas o
ajenas. Es una funcion pura (sin Django) para poder probarla aislada.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

ENTIDADES = {
    "AS": "Aguascalientes", "BC": "Baja California", "BS": "Baja California Sur",
    "CC": "Campeche", "CL": "Coahuila", "CM": "Colima", "CS": "Chiapas",
    "CH": "Chihuahua", "DF": "Ciudad de Mexico", "DG": "Durango",
    "GT": "Guanajuato", "GR": "Guerrero", "HG": "Hidalgo", "JC": "Jalisco",
    "MC": "Estado de Mexico", "MN": "Michoacan", "MS": "Morelos",
    "NT": "Nayarit", "NL": "Nuevo Leon", "OC": "Oaxaca", "PL": "Puebla",
    "QT": "Queretaro", "QR": "Quintana Roo", "SP": "San Luis Potosi",
    "SL": "Sinaloa", "SR": "Sonora", "TC": "Tabasco", "TS": "Tamaulipas",
    "TL": "Tlaxcala", "VZ": "Veracruz", "YN": "Yucatan", "ZS": "Zacatecas",
    "NE": "Nacido en el extranjero",
}

# H = hombre, M = mujer, X = no binario (vigente desde 2022).
SEXOS = {"H": "Hombre", "M": "Mujer", "X": "No binario"}

_PATRON = re.compile(
    r"^[A-Z][AEIOUX][A-Z]{2}"  # 1-4 iniciales
    r"\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])"  # 5-10 fecha
    r"[HMX]"  # 11 sexo
    r"(" + "|".join(ENTIDADES) + r")"  # 12-13 entidad
    r"[B-DF-HJ-NP-TV-Z]{3}"  # 14-16 consonantes internas
    r"[0-9A-Z]"  # 17 homoclave
    r"\d$"  # 18 digito verificador
)

_DICCIONARIO = "0123456789ABCDEFGHIJKLMNÑOPQRSTUVWXYZ"

_PARTICULAS = {
    "DA", "DAS", "DE", "DEL", "DER", "DI", "DIE", "DD", "EL", "LA",
    "LOS", "LAS", "LE", "LES", "MAC", "MC", "VAN", "VON", "Y",
}
_NOMBRES_COMUNES = {"MARIA", "MA", "MA.", "M", "M.", "JOSE", "J", "J."}

_ALTISONANTES = {
    "BACA", "BAKA", "BUEI", "BUEY", "CACA", "CACO", "CAGA", "CAGO", "CAKA",
    "CAKO", "COGE", "COGI", "COJA", "COJE", "COJI", "COJO", "COLA", "CULO",
    "FALO", "FETO", "GETA", "GUEI", "GUEY", "JETA", "JOTO", "KACA", "KACO",
    "KAGA", "KAGO", "KAKA", "KAKO", "KOGE", "KOGI", "KOJA", "KOJE", "KOJI",
    "KOJO", "KOLA", "KULO", "LILO", "LOCA", "LOCO", "LOKA", "LOKO", "MAME",
    "MAMO", "MEAR", "MEAS", "MEON", "MIAR", "MION", "MOCO", "MOKO", "MULA",
    "MULO", "NACA", "NACO", "PEDA", "PEDO", "PENE", "PIPI", "PITO", "POPO",
    "PUTA", "PUTO", "QULO", "RATA", "ROBA", "ROBE", "ROBO", "RUIN", "SENO",
    "TETA", "VACA", "VAGA", "VAGO", "VAKA", "VUEI", "VUEY", "WUEI", "WUEY",
}

_VOCALES = set("AEIOU")


@dataclass
class ResultadoCurp:
    curp: str
    errores: dict = field(default_factory=dict)  # campo -> mensaje

    @property
    def valida(self):
        return not self.errores


def normalizar_curp(curp):
    return re.sub(r"\s+", "", (curp or "")).upper()


def _limpiar(texto):
    """Mayusculas, sin acentos, conserva la Ñ, sin signos raros."""
    texto = (texto or "").upper().strip()
    texto = texto.replace("Ñ", "\0")  # proteger la Ñ de la normalizacion
    texto = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    texto = texto.replace("\0", "Ñ")
    texto = re.sub(r"[^A-ZÑ\s]", " ", texto)  # guiones, puntos, apostrofes
    return " ".join(texto.split())


def _sin_particulas(texto):
    palabras = [p for p in _limpiar(texto).split() if p not in _PARTICULAS]
    return palabras or _limpiar(texto).split()


def _palabra_apellido(apellido):
    palabras = _sin_particulas(apellido)
    return palabras[0] if palabras else ""


def _palabra_nombre(nombre):
    palabras = _sin_particulas(nombre)
    if len(palabras) > 1 and palabras[0] in _NOMBRES_COMUNES:
        return palabras[1]
    return palabras[0] if palabras else ""


def _letra(c):
    return "X" if c == "Ñ" else c


def _primera_vocal_interna(palabra):
    for c in palabra[1:]:
        if c in _VOCALES:
            return c
    return "X"


def _primera_consonante_interna(palabra):
    for c in palabra[1:]:
        if c not in _VOCALES:
            return _letra(c)
    return "X"


def iniciales_esperadas(nombre, apellido_paterno, apellido_materno=""):
    """Posiciones 1-4 y 14-16 que deberia tener la CURP."""
    paterno = _palabra_apellido(apellido_paterno)
    materno = _palabra_apellido(apellido_materno) if apellido_materno else ""
    nombre_ = _palabra_nombre(nombre)
    if not paterno or not nombre_:
        raise ValueError("Se requieren nombre y apellido paterno")

    iniciales = (
        _letra(paterno[0])
        + _primera_vocal_interna(paterno)
        + (_letra(materno[0]) if materno else "X")
        + _letra(nombre_[0])
    )
    if iniciales in _ALTISONANTES:
        iniciales = iniciales[0] + "X" + iniciales[2:]

    consonantes = (
        _primera_consonante_interna(paterno)
        + (_primera_consonante_interna(materno) if materno else "X")
        + _primera_consonante_interna(nombre_)
    )
    return iniciales, consonantes


def digito_verificador(curp17):
    suma = 0
    for i, c in enumerate(curp17[:17]):
        suma += _DICCIONARIO.index(c) * (18 - i)
    return str((10 - suma % 10) % 10)


def validar_formato(curp):
    curp = normalizar_curp(curp)
    if not _PATRON.match(curp):
        return False
    return digito_verificador(curp) == curp[17]


def validar_curp(curp, *, nombre, apellido_paterno, apellido_materno="",
                 fecha_nacimiento: date, sexo, entidad_nacimiento):
    """Valida la CURP contra los datos de la persona.

    Regresa ResultadoCurp con `errores` por campo, para mostrarlos junto
    al dato que no coincide en el formulario o en la respuesta de la API.
    """
    curp = normalizar_curp(curp)
    r = ResultadoCurp(curp=curp)

    if len(curp) != 18 or not _PATRON.match(curp):
        r.errores["curp"] = "La CURP no tiene el formato oficial de 18 caracteres."
        return r
    if digito_verificador(curp) != curp[17]:
        r.errores["curp"] = "El digito verificador de la CURP no es correcto; revisa que este bien escrita."
        return r

    try:
        iniciales, consonantes = iniciales_esperadas(nombre, apellido_paterno, apellido_materno)
    except ValueError as exc:
        r.errores["nombre"] = str(exc)
        return r

    if curp[0:4] != iniciales or curp[13:16] != consonantes:
        r.errores["nombre"] = (
            "El nombre y apellidos no coinciden con la CURP. Escribelos tal "
            "como aparecen en tu acta de nacimiento."
        )

    if curp[4:10] != fecha_nacimiento.strftime("%y%m%d"):
        r.errores["fecha_nacimiento"] = "La fecha de nacimiento no coincide con la CURP."
    else:
        es_2000 = fecha_nacimiento.year >= 2000
        if es_2000 != curp[16].isalpha():
            r.errores["fecha_nacimiento"] = "El siglo de nacimiento no coincide con la CURP."

    if curp[10] != (sexo or "").upper():
        r.errores["sexo"] = "El sexo no coincide con la CURP."

    if curp[11:13] != (entidad_nacimiento or "").upper():
        r.errores["entidad_nacimiento"] = "El lugar de nacimiento no coincide con la CURP."

    return r
