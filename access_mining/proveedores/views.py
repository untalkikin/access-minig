from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import generic

from bases.excepciones import ReglaNegocioError
from bases.views import ResponsableMixin
from capacitacion import services as cap_services
from capacitacion.models import Curso

from . import services
from .forms import PersonaEditarForm, PersonaForm, RegistroEmpresaForm


def errores_a_formulario(form, exc: ReglaNegocioError):
    for campo, mensaje in exc.errores.items():
        form.add_error(campo if campo in form.fields else None, mensaje)
    if not exc.errores:
        form.add_error(None, exc.mensaje)


class RegistroEmpresa(generic.FormView):
    template_name = "proveedores/registro.html"
    form_class = RegistroEmpresaForm
    success_url = reverse_lazy("proveedores:registro_enviado")

    def form_valid(self, form):
        try:
            services.registrar_empresa(**form.a_servicio())
        except ReglaNegocioError as exc:
            mapa = {"email": "responsable_email"}
            exc.errores = {mapa.get(k, k): v for k, v in exc.errores.items()}
            errores_a_formulario(form, exc)
            return self.form_invalid(form)
        return super().form_valid(form)


class RegistroEnviado(generic.TemplateView):
    template_name = "proveedores/registro_enviado.html"


class TrabajadorList(ResponsableMixin, generic.ListView):
    template_name = "proveedores/trabajador_list.html"
    context_object_name = "personas"

    def get_queryset(self):
        return self.empresa.personal.filter(activo=True).prefetch_related("inscripciones__curso")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["empresa"] = self.empresa
        ctx["cursos"] = cap_services.cursos_disponibles()
        return ctx


class TrabajadorCrear(ResponsableMixin, generic.CreateView):
    template_name = "proveedores/trabajador_form.html"
    form_class = PersonaForm
    success_url = reverse_lazy("proveedores:trabajadores")

    def get(self, request, *args, **kwargs):
        if not self.empresa.aprobada:
            messages.warning(request, "Tu empresa aun no esta aprobada por la mina.")
            return redirect("proveedores:trabajadores")
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            self.object = services.alta_trabajador(self.empresa, form.cleaned_data)
        except ReglaNegocioError as exc:
            errores_a_formulario(form, exc)
            return self.form_invalid(form)
        messages.success(self.request, f"{self.object} registrado. Le enviamos un correo para activar su cuenta.")
        return redirect(self.success_url)


class TrabajadorEditar(ResponsableMixin, generic.UpdateView):
    template_name = "proveedores/trabajador_form.html"
    form_class = PersonaEditarForm
    success_url = reverse_lazy("proveedores:trabajadores")

    def get_queryset(self):
        return self.empresa.personal.filter(activo=True)

    def form_valid(self, form):
        services.actualizar_trabajador(self.object, form.cleaned_data)
        messages.success(self.request, "Datos actualizados.")
        return redirect(self.success_url)


class TrabajadorBaja(ResponsableMixin, generic.View):
    def post(self, request, pk):
        persona = get_object_or_404(self.empresa.personal, pk=pk, activo=True)
        services.baja_trabajador(persona)
        messages.success(request, f"{persona} fue dado de baja; su QR ya no es valido.")
        return redirect("proveedores:trabajadores")


class AsignarCurso(ResponsableMixin, generic.View):
    def post(self, request, pk):
        persona = get_object_or_404(self.empresa.personal, pk=pk, activo=True)
        curso = get_object_or_404(Curso, pk=request.POST.get("curso"), activo=True)
        try:
            cap_services.inscribir(persona, curso, por_empresa=True)
            messages.success(request, f"Se asigno '{curso}' a {persona}.")
        except ReglaNegocioError as exc:
            messages.error(request, exc.mensaje)
        return redirect("proveedores:trabajadores")
