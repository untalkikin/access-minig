import shutil
import tempfile
from datetime import timedelta

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from bases import pruebas
from bases.excepciones import ReglaNegocioError

from . import qr, services
from .models import Inscripcion

MEDIA_TMP = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class CapacitacionTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def setUp(self):
        self.persona = pruebas.persona()
        self.curso = pruebas.curso()  # 600 s, requiere 95% = 570 s
        self.insc = services.inscribir(self.persona, self.curso)

    def ver_video_completo(self):
        t = timezone.now()
        for seg in range(0, 601, 10):
            services.registrar_avance(self.insc, seg, ahora=t + timedelta(seconds=seg))
        self.insc.refresh_from_db()

    # --- Video ---------------------------------------------------------
    def test_adelantar_el_video_no_cuenta(self):
        t = timezone.now()
        services.registrar_avance(self.insc, 0, ahora=t)
        insc = services.registrar_avance(self.insc, 599, ahora=t + timedelta(seconds=10))
        self.assertLess(insc.segundos_vistos, 20)
        self.assertEqual(insc.estado, Inscripcion.Estado.VIDEO)

    def test_pausa_larga_y_salto_no_cuenta(self):
        t = timezone.now()
        services.registrar_avance(self.insc, 0, ahora=t)
        insc = services.registrar_avance(self.insc, 599, ahora=t + timedelta(hours=2))
        self.assertLessEqual(insc.segundos_vistos, 40)

    def test_ver_completo_habilita_examen(self):
        self.ver_video_completo()
        self.assertEqual(self.insc.estado, Inscripcion.Estado.EXAMEN)

    def test_no_hay_examen_sin_ver_video(self):
        with self.assertRaises(ReglaNegocioError):
            services.iniciar_examen(self.insc)

    # --- Examen --------------------------------------------------------
    def test_examen_es_estable_y_no_revela_respuestas(self):
        self.ver_video_completo()
        i1 = services.iniciar_examen(self.insc)
        i2 = services.iniciar_examen(self.insc)
        self.assertEqual(i1.pk, i2.pk)  # recargar no da otro examen
        preguntas = services.preguntas_de_intento(i1)
        self.assertEqual(len(preguntas), 4)
        self.assertNotIn("es_correcta", str(preguntas))

    def test_reprobar_y_agotar_intentos_obliga_a_ver_video(self):
        self.ver_video_completo()
        for _ in range(2):
            intento = services.iniciar_examen(self.insc)
            intento = services.calificar(intento, pruebas.respuestas(intento, correctas=1))
            self.assertFalse(intento.aprobado)
        self.insc.refresh_from_db()
        self.assertEqual(self.insc.estado, Inscripcion.Estado.VIDEO)
        self.assertEqual(self.insc.segundos_vistos, 0)

    def test_respuestas_incompletas(self):
        self.ver_video_completo()
        intento = services.iniciar_examen(self.insc)
        with self.assertRaises(ReglaNegocioError):
            services.calificar(intento, {})

    def test_aprobar_emite_certificacion_y_envia_qr(self):
        self.ver_video_completo()
        intento = services.iniciar_examen(self.insc)
        with self.captureOnCommitCallbacks(execute=True):
            intento = services.calificar(intento, pruebas.respuestas(intento, correctas=3))  # 75
        self.assertTrue(intento.aprobado)
        cert = intento.certificacion
        self.assertTrue(cert.vigente)
        self.assertRegex(cert.folio, r"^AM-\d{4}-\d{6}$")
        self.assertEqual(cert.vence, timezone.localdate() + timedelta(days=365))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].attachments[0].get_content_type(), "image/png")
        with self.assertRaises(ReglaNegocioError):
            services.calificar(intento, {})  # no se califica dos veces

    def test_no_puede_inscribirse_si_su_empresa_fue_suspendida(self):
        emp = self.persona.empresa
        emp.estado = emp.Estado.SUSPENDIDA
        emp.save()
        with self.assertRaises(ReglaNegocioError):
            services.inscribir(self.persona, pruebas.curso())


class QrTests(TestCase):
    def test_qr_firmado(self):
        class C:
            pk, nonce = 15, "abc_-123"

        texto = qr.contenido(C)
        self.assertEqual(qr.leer(texto), (15, "abc_-123"))
        self.assertIsNone(qr.leer(texto.replace("15.", "16.")))  # alterado
        self.assertIsNone(qr.leer("https://otra-cosa"))
        self.assertTrue(qr.png(texto).startswith(b"\x89PNG"))
