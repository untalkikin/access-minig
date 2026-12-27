import shutil
import tempfile
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from bases import pruebas
from capacitacion import qr
from capacitacion import services as cap
from cuentas.models import Usuario

from . import services
from .models import RegistroAcceso

MEDIA_TMP = tempfile.mkdtemp()


def certificar(persona, curso):
    insc = cap.inscribir(persona, curso)
    t = timezone.now()
    for seg in range(0, curso.duracion_segundos + 1, 10):
        cap.registrar_avance(insc, seg, ahora=t + timedelta(seconds=seg))
    intento = cap.iniciar_examen(insc)
    return cap.calificar(intento, pruebas.respuestas(intento)).certificacion


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class CasetaTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def setUp(self):
        self.guardia = pruebas.usuario(Usuario.Rol.GUARDIA)
        self.persona = pruebas.persona()
        self.cert = certificar(self.persona, pruebas.curso())
        self.codigo = qr.contenido(self.cert)

    def test_entrada_y_salida_automaticas(self):
        v, r1 = services.registrar(self.codigo, self.guardia)
        self.assertTrue(v.permitido)
        self.assertEqual(r1.tipo, RegistroAcceso.Tipo.ENTRADA)
        self.assertEqual(list(services.personas_dentro()), [self.persona])
        _, r2 = services.registrar(self.codigo, self.guardia)
        self.assertEqual(r2.tipo, RegistroAcceso.Tipo.SALIDA)
        self.assertEqual(list(services.personas_dentro()), [])

    def test_qr_alterado(self):
        v, r = services.registrar(self.codigo[:-1] + "x", self.guardia)
        self.assertFalse(v.permitido)
        self.assertEqual(v.motivo, "qr_invalido")
        self.assertEqual(r.resultado, RegistroAcceso.Resultado.DENEGADO)  # queda en bitacora

    def test_qr_reemplazado_por_uno_nuevo(self):
        cap.reenviar_certificacion(self.cert, rotar=True)
        self.assertEqual(services.verificar(self.codigo).motivo, "qr_reemplazado")
        self.cert.refresh_from_db()
        self.assertTrue(services.verificar(qr.contenido(self.cert)).permitido)

    def test_vencida(self):
        self.cert.vence = timezone.localdate() - timedelta(days=1)
        self.cert.save()
        self.assertEqual(services.verificar(self.codigo).motivo, "vencida")

    def test_revocada(self):
        cap.revocar_certificacion(self.cert, self.guardia, "Uso indebido")
        self.assertEqual(services.verificar(self.codigo).motivo, "revocada")

    def test_empresa_suspendida(self):
        emp = self.persona.empresa
        emp.estado = emp.Estado.SUSPENDIDA
        emp.save()
        self.assertEqual(services.verificar(self.codigo).motivo, "empresa_no_aprobada")

    def test_puede_salir_aunque_el_qr_ya_no_valga(self):
        services.registrar(self.codigo, self.guardia)
        cap.revocar_certificacion(self.cert, self.guardia, "Incidente")
        v, r = services.registrar(self.codigo, self.guardia)
        self.assertFalse(v.permitido)
        self.assertEqual(r.tipo, RegistroAcceso.Tipo.SALIDA)
        self.assertEqual(r.resultado, RegistroAcceso.Resultado.PERMITIDO)
        self.assertEqual(list(services.personas_dentro()), [])
