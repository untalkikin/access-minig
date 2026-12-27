from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views import generic

from bases.excepciones import ReglaNegocioError
from bases.views import PersonaMixin

from . import services
from .models import Certificacion, Curso, Inscripcion, Intento


class MisCursos(PersonaMixin, generic.TemplateView):
    template_name = "capacitacion/mis_cursos.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        inscripciones = {i.curso_id: i for i in self.persona.inscripciones.select_related("curso")}
        cursos = list(services.cursos_disponibles())
        for c in cursos:
            c.inscripcion = inscripciones.get(c.pk)
        # Primero los que la empresa le asigno.
        cursos.sort(key=lambda c: (not (c.inscripcion and c.inscripcion.asignada_por_empresa), c.orden))
        ctx["cursos"] = cursos
        return ctx


class Inscribirse(PersonaMixin, generic.View):
    def post(self, request, curso_id):
        curso = get_object_or_404(Curso, pk=curso_id, activo=True)
        try:
            inscripcion = services.inscribir(self.persona, curso)
        except ReglaNegocioError as exc:
            messages.error(request, exc.mensaje)
            return redirect("capacitacion:mis_cursos")
        return redirect("capacitacion:curso", pk=inscripcion.pk)


class CursoVer(PersonaMixin, generic.DetailView):
    """Reproductor del video. El avance lo valida el servidor via API."""

    template_name = "capacitacion/curso.html"
    context_object_name = "inscripcion"

    def get_queryset(self):
        return Inscripcion.objects.filter(persona=self.persona).select_related("curso")


class Examen(PersonaMixin, generic.View):
    template_name = "capacitacion/examen.html"

    def _inscripcion(self, pk):
        return get_object_or_404(Inscripcion.objects.select_related("curso"), pk=pk, persona=self.persona)

    def get(self, request, pk):
        inscripcion = self._inscripcion(pk)
        try:
            intento = services.iniciar_examen(inscripcion)
        except ReglaNegocioError as exc:
            messages.error(request, exc.mensaje)
            return redirect("capacitacion:curso", pk=pk)
        return render(request, self.template_name, {
            "inscripcion": inscripcion,
            "intento": intento,
            "preguntas": services.preguntas_de_intento(intento),
        })

    def post(self, request, pk):
        inscripcion = self._inscripcion(pk)
        intento = get_object_or_404(
            Intento, pk=request.POST.get("intento"), inscripcion=inscripcion, terminado__isnull=True
        )
        respuestas = {
            clave.removeprefix("p_"): valor
            for clave, valor in request.POST.items()
            if clave.startswith("p_") and valor.isdigit()
        }
        try:
            intento = services.calificar(intento, respuestas)
        except ReglaNegocioError as exc:
            messages.error(request, exc.mensaje)
            return redirect("capacitacion:examen", pk=pk)
        return redirect("capacitacion:resultado", pk=intento.pk)


class Resultado(PersonaMixin, generic.DetailView):
    template_name = "capacitacion/resultado.html"
    context_object_name = "intento"

    def get_queryset(self):
        return Intento.objects.filter(inscripcion__persona=self.persona, terminado__isnull=False).select_related(
            "inscripcion__curso"
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["intentos_restantes"] = services.intentos_restantes(self.object.inscripcion)
        ctx["certificacion"] = getattr(self.object, "certificacion", None)
        return ctx


class Renovar(PersonaMixin, generic.View):
    def post(self, request, pk):
        inscripcion = get_object_or_404(Inscripcion, pk=pk, persona=self.persona)
        try:
            services.renovar(inscripcion)
        except ReglaNegocioError as exc:
            messages.error(request, exc.mensaje)
        return redirect("capacitacion:curso", pk=pk)


class MisCertificaciones(PersonaMixin, generic.ListView):
    template_name = "capacitacion/mis_certificaciones.html"
    context_object_name = "certificaciones"

    def get_queryset(self):
        return Certificacion.objects.filter(persona=self.persona).select_related("curso")


class Reenviar(PersonaMixin, generic.View):
    def post(self, request, pk):
        cert = get_object_or_404(Certificacion, pk=pk, persona=self.persona)
        try:
            services.reenviar_certificacion(cert, rotar=request.POST.get("nuevo") == "1")
            messages.success(request, "Te reenviamos el QR a tu correo.")
        except ReglaNegocioError as exc:
            messages.error(request, exc.mensaje)
        return redirect("capacitacion:mis_certificaciones")
