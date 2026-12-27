from django.urls import path

from . import views

urlpatterns = [
    path("", views.MisCursos.as_view(), name="mis_cursos"),
    path("inscribirse/<int:curso_id>/", views.Inscribirse.as_view(), name="inscribirse"),
    path("curso/<int:pk>/", views.CursoVer.as_view(), name="curso"),
    path("curso/<int:pk>/examen/", views.Examen.as_view(), name="examen"),
    path("curso/<int:pk>/renovar/", views.Renovar.as_view(), name="renovar"),
    path("resultado/<int:pk>/", views.Resultado.as_view(), name="resultado"),
    path("certificaciones/", views.MisCertificaciones.as_view(), name="mis_certificaciones"),
    path("certificaciones/<int:pk>/reenviar/", views.Reenviar.as_view(), name="reenviar"),
]
