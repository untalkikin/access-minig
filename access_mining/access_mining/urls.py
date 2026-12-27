from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Access Mining - Administracion"
admin.site.site_title = "Access Mining"
admin.site.index_title = "Panel de la mina"

urlpatterns = [
    path("", include(("bases.urls", "bases"), namespace="bases")),
    path("cuentas/", include(("cuentas.urls", "cuentas"), namespace="cuentas")),
    path("proveedores/", include(("proveedores.urls", "proveedores"), namespace="proveedores")),
    path("capacitacion/", include(("capacitacion.urls", "capacitacion"), namespace="capacitacion")),
    path("acceso/", include(("acceso.urls", "acceso"), namespace="acceso")),
    path("api/", include(("api.urls", "api"), namespace="api")),
    path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
