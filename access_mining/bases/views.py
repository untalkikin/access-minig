from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views import generic


class SinPrivilegios(LoginRequiredMixin):
    """Base de las vistas web con control por rol.

    Cada subclase define `tiene_acceso(usuario)`. Sin sesion -> login;
    con sesion pero sin permiso -> pagina "sin privilegios".
    """

    login_url = "bases:login"

    def tiene_acceso(self, usuario):
        return True

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not self.tiene_acceso(request.user):
            return redirect("bases:sin_privilegios")
        return super().dispatch(request, *args, **kwargs)


class ResponsableMixin(SinPrivilegios):
    def tiene_acceso(self, usuario):
        return hasattr(usuario, "empresa_responsable")

    @property
    def empresa(self):
        return self.request.user.empresa_responsable


class PersonaMixin(SinPrivilegios):
    def tiene_acceso(self, usuario):
        return hasattr(usuario, "persona") and usuario.persona.activo

    @property
    def persona(self):
        return self.request.user.persona


class GuardiaMixin(SinPrivilegios):
    def tiene_acceso(self, usuario):
        return usuario.es_guardia or usuario.es_admin_mina


class Home(SinPrivilegios, generic.TemplateView):
    template_name = "bases/home.html"

    def get(self, request, *args, **kwargs):
        u = request.user
        # Atajos: quien tiene un solo papel va directo a su pantalla.
        if u.es_guardia:
            return redirect("acceso:caseta")
        if u.es_trabajador and hasattr(u, "persona"):
            return redirect("capacitacion:mis_cursos")
        return super().get(request, *args, **kwargs)


class HomeSinPrivilegios(LoginRequiredMixin, generic.TemplateView):
    login_url = "bases:login"
    template_name = "bases/sin_privilegios.html"
