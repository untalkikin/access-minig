from django.urls import path

from . import views

urlpatterns = [
    path("registro/", views.RegistroEmpresa.as_view(), name="registro"),
    path("registro/enviado/", views.RegistroEnviado.as_view(), name="registro_enviado"),
    path("trabajadores/", views.TrabajadorList.as_view(), name="trabajadores"),
    path("trabajadores/nuevo/", views.TrabajadorCrear.as_view(), name="trabajador_nuevo"),
    path("trabajadores/<int:pk>/editar/", views.TrabajadorEditar.as_view(), name="trabajador_editar"),
    path("trabajadores/<int:pk>/baja/", views.TrabajadorBaja.as_view(), name="trabajador_baja"),
    path("trabajadores/<int:pk>/asignar/", views.AsignarCurso.as_view(), name="asignar_curso"),
]
