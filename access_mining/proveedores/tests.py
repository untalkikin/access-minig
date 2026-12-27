from datetime import date

from django.core import mail
from django.test import SimpleTestCase, TestCase

from bases import pruebas
from bases.excepciones import ReglaNegocioError

from . import services
from .curp import iniciales_esperadas, validar_curp, validar_formato
from .models import EmpresaProveedora


class CurpTests(SimpleTestCase):
    # CURPs reales publicadas (ejemplo oficial de RENAPO y una figura publica).
    GLORIA = dict(nombre="Gloria", apellido_paterno="Hernandez", apellido_materno="Garcia",
                  fecha_nacimiento=date(1956, 4, 27), sexo="M", entidad_nacimiento="VZ")

    def test_curps_reales_validas(self):
        self.assertTrue(validar_formato("HEGG560427MVZRRL04"))
        self.assertTrue(validar_formato("LOOA531113HTCPBN07"))
        self.assertTrue(validar_curp("HEGG560427MVZRRL04", **self.GLORIA).valida)
        self.assertTrue(validar_curp(
            "looa 531113 htcpbn07", nombre="Andrés Manuel", apellido_paterno="López", apellido_materno="Obrador",
            fecha_nacimiento=date(1953, 11, 13), sexo="H", entidad_nacimiento="TC",
        ).valida)

    def test_digito_verificador_incorrecto(self):
        r = validar_curp("HEGG560427MVZRRL05", **self.GLORIA)
        self.assertIn("curp", r.errores)

    def test_formato_invalido(self):
        self.assertIn("curp", validar_curp("ABC123", **self.GLORIA).errores)

    def test_detecta_cada_dato_que_no_coincide(self):
        r = validar_curp("HEGG560427MVZRRL04", **{**self.GLORIA, "nombre": "Guadalupe"})
        self.assertEqual(set(r.errores), {"nombre"})
        r = validar_curp("HEGG560427MVZRRL04", **{**self.GLORIA, "fecha_nacimiento": date(1956, 4, 28)})
        self.assertEqual(set(r.errores), {"fecha_nacimiento"})
        r = validar_curp("HEGG560427MVZRRL04", **{**self.GLORIA, "sexo": "H"})
        self.assertEqual(set(r.errores), {"sexo"})
        r = validar_curp("HEGG560427MVZRRL04", **{**self.GLORIA, "entidad_nacimiento": "JC"})
        self.assertEqual(set(r.errores), {"entidad_nacimiento"})

    def test_siglo_por_homoclave(self):
        c = pruebas.curp_para("Ana", "Ruiz", "Soto", date(2001, 3, 4), sexo="M", homoclave="0")
        r = validar_curp(c, nombre="Ana", apellido_paterno="Ruiz", apellido_materno="Soto",
                         fecha_nacimiento=date(2001, 3, 4), sexo="M", entidad_nacimiento="JC")
        self.assertIn("fecha_nacimiento", r.errores)

    def test_reglas_de_nombres(self):
        # MARIA / JOSE como primer nombre se brincan
        self.assertEqual(iniciales_esperadas("Maria Fernanda", "Ruiz", "Soto")[0], "RUSF")
        self.assertEqual(iniciales_esperadas("Jose Luis", "Ruiz", "Soto")[0], "RUSL")
        self.assertEqual(iniciales_esperadas("Maria", "Ruiz", "Soto")[0], "RUSM")
        # Particulas en apellidos compuestos
        self.assertEqual(iniciales_esperadas("Ana", "de la Torre", "del Valle")[0], "TOVA")
        # Sin segundo apellido -> X ; Ñ -> X
        self.assertEqual(iniciales_esperadas("Ana", "Ñuñez", ""), ("XUXA", "XXN"))
        # Palabra altisonante: la segunda letra se cambia por X
        self.assertEqual(iniciales_esperadas("Ana", "Pugh", "Torres")[0], "PXTA")


class ProveedoresServiciosTests(TestCase):
    def test_registro_de_empresa_queda_pendiente_y_avisa(self):
        with self.captureOnCommitCallbacks(execute=True):
            emp = services.registrar_empresa(
                empresa={"razon_social": "Garrafones Sierra", "rfc": "gsi010101ab1", "giro": "Agua",
                         "telefono": "5512345678", "email": "contacto@gs.com"},
                responsable={"nombre": "Luis", "apellidos": "Mora", "email": "Luis@GS.com", "telefono": "55"},
                password="Clave-Segura-123",
            )
        self.assertEqual(emp.estado, EmpresaProveedora.Estado.PENDIENTE)
        self.assertEqual(emp.rfc, "GSI010101AB1")
        self.assertEqual(emp.responsable.email, "luis@gs.com")
        self.assertEqual(len(mail.outbox), 1)

    def test_no_registra_personal_si_no_esta_aprobada(self):
        emp = pruebas.empresa(estado=EmpresaProveedora.Estado.PENDIENTE)
        with self.assertRaises(ReglaNegocioError) as ctx:
            services.alta_trabajador(emp, {})
        self.assertEqual(ctx.exception.codigo, "empresa_no_aprobada")

    def _datos(self, **extra):
        d = dict(nombre="Gloria", apellido_paterno="Hernandez", apellido_materno="Garcia",
                 fecha_nacimiento=date(1956, 4, 27), sexo="M", entidad_nacimiento="VZ",
                 curp="HEGG560427MVZRRL04", telefono="5500000000", email="gloria@ejemplo.com")
        d.update(extra)
        return d

    def test_alta_trabajador_valida_curp_y_envia_activacion(self):
        emp = pruebas.empresa()
        with self.captureOnCommitCallbacks(execute=True):
            p = services.alta_trabajador(emp, self._datos())
        self.assertEqual(p.usuario.rol, "TRABAJADOR")
        self.assertFalse(p.usuario.has_usable_password())
        self.assertIn("/cuentas/activar/", mail.outbox[0].body)

    def test_alta_rechaza_curp_que_no_coincide(self):
        emp = pruebas.empresa()
        with self.assertRaises(ReglaNegocioError) as ctx:
            services.alta_trabajador(emp, self._datos(nombre="Guadalupe"))
        self.assertIn("nombre", ctx.exception.errores)

    def test_curp_duplicada_en_otra_empresa(self):
        services.alta_trabajador(pruebas.empresa(), self._datos())
        with self.assertRaises(ReglaNegocioError) as ctx:
            services.alta_trabajador(pruebas.empresa(), self._datos(email="otro@ejemplo.com"))
        self.assertIn("otra empresa", ctx.exception.mensaje)

    def test_responsable_puede_registrarse_como_persona(self):
        emp = pruebas.empresa()
        p = services.alta_trabajador(emp, self._datos(email=emp.responsable.email))
        self.assertEqual(p.usuario, emp.responsable)

    def test_baja_desactiva_usuario(self):
        p = pruebas.persona()
        services.baja_trabajador(p)
        p.refresh_from_db()
        self.assertFalse(p.activo)
        self.assertFalse(p.usuario.is_active)
