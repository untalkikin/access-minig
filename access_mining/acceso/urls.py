from django.urls import path

from . import views

urlpatterns = [
    path("caseta/", views.Caseta.as_view(), name="caseta"),
    path("dentro/", views.PersonasDentro.as_view(), name="dentro"),
]
