from django.views import generic

from bases.views import GuardiaMixin

from . import services


class Caseta(GuardiaMixin, generic.TemplateView):
    """Pantalla del guardia: escanea con la camara del celular/tablet."""

    template_name = "acceso/caseta.html"


class PersonasDentro(GuardiaMixin, generic.ListView):
    template_name = "acceso/dentro.html"
    context_object_name = "personas"

    def get_queryset(self):
        return services.personas_dentro()
