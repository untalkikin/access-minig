"""API REST v1. Punto unico de entrada para la web y la futura app movil.

Los serializers y vistas viven en cada app de dominio (api_views.py);
aqui solo se ensamblan las rutas y se versiona.
"""

from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from acceso import api_views as acceso
from capacitacion import api_views as capacitacion
from cuentas import api_views as cuentas
from proveedores import api_views as proveedores

router = DefaultRouter()
router.register("proveedores/trabajadores", proveedores.TrabajadorViewSet, basename="trabajador")
router.register("capacitacion/cursos", capacitacion.CursoViewSet, basename="curso")
router.register("capacitacion/inscripciones", capacitacion.InscripcionViewSet, basename="inscripcion")
router.register("capacitacion/certificaciones", capacitacion.CertificacionViewSet, basename="certificacion")

v1 = [
    path("auth/token/", cuentas.LoginView.as_view(), name="token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout/", cuentas.LogoutView.as_view(), name="logout"),
    path("auth/yo/", cuentas.YoView.as_view(), name="yo"),
    path("proveedores/registro/", proveedores.RegistroEmpresaView.as_view(), name="registro_empresa"),
    path("proveedores/mi-empresa/", proveedores.MiEmpresaView.as_view(), name="mi_empresa"),
    path("proveedores/validar-curp/", proveedores.ValidarCurpView.as_view(), name="validar_curp"),
    path("acceso/escanear/", acceso.EscanearView.as_view(), name="escanear"),
    path("acceso/bitacora/", acceso.BitacoraView.as_view(), name="bitacora"),
    path("acceso/dentro/", acceso.PersonasDentroView.as_view(), name="dentro"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("v1/", include(v1)),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="api:schema"), name="docs"),
]
