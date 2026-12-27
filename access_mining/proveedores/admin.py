from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.shortcuts import render

from bases.admin import AuditoriaAdmin
from bases.excepciones import ReglaNegocioError

from . import services
from .models import EmpresaProveedora, Persona


class PersonaInline(admin.TabularInline):
    model = Persona
    fields = ("nombre", "apellido_paterno", "apellido_materno", "curp", "puesto", "activo")
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


class MotivoForm(forms.Form):
    motivo = forms.CharField(widget=forms.Textarea, label="Motivo")


@admin.register(EmpresaProveedora)
class EmpresaProveedoraAdmin(AuditoriaAdmin):
    list_display = ("razon_social", "rfc", "giro", "responsable", "estado", "num_personal", "creado")
    list_filter = ("estado", "activo")
    search_fields = ("razon_social", "nombre_comercial", "rfc", "responsable__email")
    readonly_fields = ("responsable", "estado", "motivo_estado", "fecha_revision", "revisado_por") + AuditoriaAdmin.readonly_fields
    inlines = [PersonaInline]
    actions = ["aprobar", "rechazar", "suspender"]

    @admin.display(description="Personal")
    def num_personal(self, obj):
        return obj.personal.filter(activo=True).count()

    def has_add_permission(self, request):
        return False  # las empresas se registran solas desde el sitio

    def _cambiar(self, request, queryset, estado, motivo=""):
        for empresa in queryset:
            try:
                services.cambiar_estado_empresa(empresa, estado, request.user, motivo)
            except ReglaNegocioError as exc:
                self.message_user(request, f"{empresa}: {exc.mensaje}", messages.ERROR)
                return
        self.message_user(request, f"{queryset.count()} empresa(s) actualizadas.", messages.SUCCESS)

    @admin.action(description="Aprobar empresas seleccionadas")
    def aprobar(self, request, queryset):
        self._cambiar(request, queryset, EmpresaProveedora.Estado.APROBADA)

    def _con_motivo(self, request, queryset, estado, titulo):
        if "aplicar" in request.POST:
            form = MotivoForm(request.POST)
            if form.is_valid():
                self._cambiar(request, queryset, estado, form.cleaned_data["motivo"])
                return None
        else:
            form = MotivoForm()
        return render(request, "admin/proveedores/motivo.html", {
            "titulo": titulo, "form": form, "empresas": queryset,
            "accion": request.POST.get("action"), "checkbox": ACTION_CHECKBOX_NAME,
            "opts": self.model._meta,
        })

    @admin.action(description="Rechazar empresas seleccionadas")
    def rechazar(self, request, queryset):
        return self._con_motivo(request, queryset, EmpresaProveedora.Estado.RECHAZADA, "Rechazar empresas")

    @admin.action(description="Suspender empresas seleccionadas (sus QR dejan de valer)")
    def suspender(self, request, queryset):
        return self._con_motivo(request, queryset, EmpresaProveedora.Estado.SUSPENDIDA, "Suspender empresas")


@admin.register(Persona)
class PersonaAdmin(AuditoriaAdmin):
    list_display = ("nombre_completo", "curp", "empresa", "puesto", "telefono", "activo")
    list_filter = ("empresa", "activo", "entidad_nacimiento")
    search_fields = ("nombre", "apellido_paterno", "apellido_materno", "curp", "email")
    readonly_fields = ("usuario",) + AuditoriaAdmin.readonly_fields
