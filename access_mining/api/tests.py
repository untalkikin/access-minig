"""Pruebas de punta a punta de la API, como la usaria la app movil (JWT)."""

import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from bases import pruebas
from capacitacion.models import Inscripcion
from cuentas.models import Usuario

MEDIA_TMP = tempfile.mkdtemp()
CLAVE = "Clave-Segura-123"


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class ApiFlujoCompletoTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def cliente(self, usuario):
        c = APIClient()
        r = c.post(reverse("api:token"), {"email": usuario.email, "password": CLAVE}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        return c

    def test_sin_token_401(self):
        self.assertEqual(APIClient().get(reverse("api:yo")).status_code, 401)

    def test_registro_publico_de_empresa(self):
        r = APIClient().post(reverse("api:registro_empresa"), {
            "razon_social": "EPP Mineros", "rfc": "EMI010101AB1", "giro": "Equipo de proteccion",
            "telefono": "5512345678", "email": "ventas@epp.com", "responsable_nombre": "Ana",
            "responsable_apellidos": "Ruiz", "responsable_email": "ana@epp.com",
            "responsable_telefono": "5511112222", "password": CLAVE,
        }, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["estado"], "PENDIENTE")

    def test_responsable_registra_trabajador_y_error_curp_uniforme(self):
        emp = pruebas.empresa()
        c = self.cliente(emp.responsable)
        datos = {"nombre": "Gloria", "apellido_paterno": "Hernandez", "apellido_materno": "Garcia",
                 "fecha_nacimiento": "1956-04-27", "sexo": "M", "entidad_nacimiento": "VZ",
                 "curp": "HEGG560427MVZRRL04", "telefono": "5500000000", "email": "gloria@ejemplo.com"}
        r = c.post("/api/v1/proveedores/trabajadores/", {**datos, "nombre": "Lupita"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["codigo"], "curp_invalida")
        self.assertIn("nombre", r.data["errores"])
        r = c.post("/api/v1/proveedores/trabajadores/", datos, format="json")
        self.assertEqual(r.status_code, 201, r.content)

    def test_responsable_no_ve_personal_de_otra_empresa(self):
        ajena = pruebas.persona()
        c = self.cliente(pruebas.empresa().responsable)
        self.assertEqual(c.get(f"/api/v1/proveedores/trabajadores/{ajena.pk}/").status_code, 404)
        self.assertEqual(c.get("/api/v1/proveedores/trabajadores/").data["count"], 0)

    def test_trabajador_no_puede_usar_caseta(self):
        p = pruebas.persona()
        r = self.cliente(p.usuario).post(reverse("api:escanear"), {"qr": "x"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_flujo_trabajador_hasta_caseta(self):
        p = pruebas.persona()
        curso = pruebas.curso()
        c = self.cliente(p.usuario)

        self.assertEqual(c.get("/api/v1/capacitacion/cursos/").data["count"], 1)
        r = c.post("/api/v1/capacitacion/inscripciones/", {"curso_id": curso.pk}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        insc_id = r.data["id"]

        # Examen bloqueado hasta ver el video.
        r = c.get(f"/api/v1/capacitacion/inscripciones/{insc_id}/examen/")
        self.assertEqual(r.data["codigo"], "video_incompleto")

        # Latidos cada 10 s con reloj simulado.
        inicio = timezone.now()
        for seg in range(0, 601, 10):
            with mock.patch("django.utils.timezone.now", return_value=inicio + timedelta(seconds=seg)):
                r = c.post(f"/api/v1/capacitacion/inscripciones/{insc_id}/avance/", {"posicion": seg}, format="json")
        self.assertEqual(r.data["estado"], Inscripcion.Estado.EXAMEN)

        r = c.get(f"/api/v1/capacitacion/inscripciones/{insc_id}/examen/")
        self.assertEqual(len(r.data["preguntas"]), 4)
        self.assertNotIn("es_correcta", str(r.data))
        intento = Inscripcion.objects.get(pk=insc_id).intentos.get()
        r = c.post(f"/api/v1/capacitacion/inscripciones/{insc_id}/examen/",
                   {"respuestas": pruebas.respuestas(intento)}, format="json")
        self.assertTrue(r.data["aprobado"], r.data)
        cert_id = r.data["certificacion"]

        r = c.get(f"/api/v1/capacitacion/certificaciones/{cert_id}/")
        self.assertEqual(r.data["estado"], "VIGENTE")
        codigo_qr = r.data["qr"]
        r = c.get(f"/api/v1/capacitacion/certificaciones/{cert_id}/qr.png/")
        self.assertEqual(r["Content-Type"], "image/png")

        guardia = self.cliente(pruebas.usuario(Usuario.Rol.GUARDIA))
        r = guardia.post(reverse("api:escanear"), {"qr": codigo_qr}, format="json")
        self.assertTrue(r.data["permitido"], r.data)
        self.assertEqual(r.data["persona"]["curp"], p.curp)
        self.assertEqual(len(guardia.get(reverse("api:dentro")).data), 1)

    def test_logout_invalida_refresh(self):
        u = pruebas.usuario()
        c = APIClient()
        tokens = c.post(reverse("api:token"), {"email": u.email, "password": CLAVE}, format="json").data
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(c.post(reverse("api:logout"), {"refresh": tokens["refresh"]}, format="json").status_code, 205)
        r = APIClient().post(reverse("api:token_refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(r.status_code, 401)


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class PaginasWebTests(TestCase):
    """Que cada pantalla cargue para su rol (atrapa errores de plantilla)."""

    def entrar(self, usuario):
        self.client.force_login(usuario)

    def test_anonimo_va_a_login(self):
        r = self.client.get("/")
        self.assertRedirects(r, "/login/?next=/")
        for url in ("/login/", "/proveedores/registro/", "/cuentas/recuperar/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_pantallas_de_responsable(self):
        emp = pruebas.empresa()
        p = pruebas.persona(emp)
        pruebas.curso()
        self.entrar(emp.responsable)
        for url in ("/", "/proveedores/trabajadores/", "/proveedores/trabajadores/nuevo/",
                    f"/proveedores/trabajadores/{p.pk}/editar/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/acceso/caseta/").status_code, 302)  # sin privilegios

    def test_pantallas_de_trabajador(self):
        from capacitacion import services as cap
        p = pruebas.persona()
        insc = cap.inscribir(p, pruebas.curso())
        self.entrar(p.usuario)
        self.assertRedirects(self.client.get("/"), "/capacitacion/")
        for url in ("/capacitacion/", f"/capacitacion/curso/{insc.pk}/", "/capacitacion/certificaciones/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_pantallas_de_guardia(self):
        self.entrar(pruebas.usuario(Usuario.Rol.GUARDIA))
        self.assertRedirects(self.client.get("/"), "/acceso/caseta/")
        for url in ("/acceso/caseta/", "/acceso/dentro/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_logout_por_post(self):
        self.entrar(pruebas.usuario())
        self.assertRedirects(self.client.post("/logout/"), "/login/")


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class AdminTests(TestCase):
    def test_pantallas_del_admin(self):
        admin = Usuario.objects.create_superuser(email="admin@mina.com", password=CLAVE)
        self.client.force_login(admin)
        c = pruebas.curso()
        p = pruebas.persona()
        urls = ["/admin/"]
        for modelo in ("capacitacion/curso", "capacitacion/pregunta", "capacitacion/inscripcion",
                       "capacitacion/certificacion", "proveedores/empresaproveedora", "proveedores/persona",
                       "acceso/registroacceso", "cuentas/usuario", "bases/configuracionmina"):
            urls.append(f"/admin/{modelo}/")
        urls += ["/admin/capacitacion/curso/add/", f"/admin/capacitacion/curso/{c.pk}/change/",
                 f"/admin/capacitacion/pregunta/{c.preguntas.first().pk}/change/",
                 f"/admin/proveedores/empresaproveedora/{p.empresa.pk}/change/"]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_pregunta_exige_una_sola_correcta(self):
        admin = Usuario.objects.create_superuser(email="admin@mina.com", password=CLAVE)
        self.client.force_login(admin)
        c = pruebas.curso(preguntas=0)
        datos = {"curso": c.pk, "texto": "Que haces si suena la alarma?", "orden": 0, "activo": "on",
                 "opciones-TOTAL_FORMS": 2, "opciones-INITIAL_FORMS": 0, "opciones-MIN_NUM_FORMS": 2,
                 "opciones-MAX_NUM_FORMS": 1000,
                 "opciones-0-texto": "Ir al punto de reunion", "opciones-0-es_correcta": "on",
                 "opciones-1-texto": "Seguir trabajando", "opciones-1-es_correcta": "on"}
        r = self.client.post("/admin/capacitacion/pregunta/add/", datos)
        self.assertContains(r, "exactamente una opcion")
        del datos["opciones-1-es_correcta"]
        r = self.client.post("/admin/capacitacion/pregunta/add/", datos)
        self.assertEqual(r.status_code, 302)

    def test_rechazar_pide_motivo(self):
        admin = Usuario.objects.create_superuser(email="admin@mina.com", password=CLAVE)
        self.client.force_login(admin)
        emp = pruebas.empresa(estado="PENDIENTE")
        url = "/admin/proveedores/empresaproveedora/"
        r = self.client.post(url, {"action": "rechazar", "_selected_action": [emp.pk]})
        self.assertContains(r, "Motivo")
        r = self.client.post(url, {"action": "rechazar", "_selected_action": [emp.pk], "aplicar": "1",
                                   "motivo": "Documentacion incompleta"})
        emp.refresh_from_db()
        self.assertEqual(emp.estado, "RECHAZADA")
