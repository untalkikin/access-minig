from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.html import format_html

from bases.admin import AuditoriaAdmin

from . import services
from .models import Certificacion, Curso, Inscripcion, Intento, Opcion, Pregunta


class PreguntaInline(admin.TabularInline):
    model = Pregunta
    fields = ("orden", "texto", "activo", "opciones_link")
    readonly_fields = ("opciones_link",)
    extra = 1

    @admin.display(description="Opciones")
    def opciones_link(self, obj):
        if not obj.pk:
            return "Guarda primero"
        url = reverse("admin:capacitacion_pregunta_change", args=[obj.pk])
        n = obj.opciones.count()
        return format_html('<a href="{}">Editar opciones ({})</a>', url, n)


@admin.register(Curso)
class CursoAdmin(AuditoriaAdmin):
    list_display = ("nombre", "duracion_legible", "calificacion_minima", "vigencia_dias", "num_preguntas", "activo")
    list_filter = ("activo",)
    search_fields = ("nombre",)
    inlines = [PreguntaInline]
    fieldsets = (
        (None, {"fields": ("nombre", "descripcion", "dirigido_a", "orden", "activo")}),
        ("Video", {"fields": ("video", "miniatura", "duracion_segundos", "porcentaje_video_requerido")}),
        ("Examen y vigencia", {"fields": ("calificacion_minima", "preguntas_por_examen", "intentos_maximos", "vigencia_dias")}),
        ("Auditoria", {"classes": ("collapse",), "fields": AuditoriaAdmin.readonly_fields}),
    )

    @admin.display(description="Duracion")
    def duracion_legible(self, obj):
        h, resto = divmod(obj.duracion_segundos, 3600)
        return f"{h}h {resto // 60:02d}m"

    @admin.display(description="Preguntas")
    def num_preguntas(self, obj):
        return obj.preguntas.filter(activo=True).count()


class OpcionFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        vivas = [f for f in self.forms if f.cleaned_data and not f.cleaned_data.get("DELETE")]
        if len(vivas) < 2:
            raise ValidationError("Cada pregunta necesita al menos 2 opciones.")
        correctas = sum(1 for f in vivas if f.cleaned_data.get("es_correcta"))
        if correctas != 1:
            raise ValidationError("Marca exactamente una opcion como correcta.")


class OpcionInline(admin.TabularInline):
    model = Opcion
    formset = OpcionFormSet
    extra = 4
    min_num = 2


@admin.register(Pregunta)
class PreguntaAdmin(AuditoriaAdmin):
    list_display = ("texto", "curso", "orden", "activo")
    list_filter = ("curso", "activo")
    search_fields = ("texto",)
    inlines = [OpcionInline]
    fields = ("curso", "texto", "orden", "activo") + AuditoriaAdmin.readonly_fields


class IntentoInline(admin.TabularInline):
    model = Intento
    fields = ("iniciado", "terminado", "aciertos", "total", "calificacion", "aprobado")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Inscripcion)
class InscripcionAdmin(AuditoriaAdmin):
    list_display = ("persona", "curso", "estado", "porcentaje_visto", "intentos_usados", "asignada_por_empresa")
    list_filter = ("estado", "curso", "persona__empresa")
    search_fields = ("persona__nombre", "persona__apellido_paterno", "persona__curp")
    readonly_fields = (
        "persona", "curso", "estado", "segundos_vistos", "ultimo_latido", "video_completado_en", "intentos_usados",
    ) + AuditoriaAdmin.readonly_fields
    inlines = [IntentoInline]

    def has_add_permission(self, request):
        return False


class CertificacionForm(forms.ModelForm):
    class Meta:
        model = Certificacion
        fields = ("revocada", "motivo_revocacion")

    def clean(self):
        datos = super().clean()
        if datos.get("revocada") and not datos.get("motivo_revocacion"):
            self.add_error("motivo_revocacion", "Indica el motivo de la revocacion.")
        return datos


@admin.register(Certificacion)
class CertificacionAdmin(admin.ModelAdmin):
    form = CertificacionForm
    list_display = ("folio", "persona", "empresa", "curso", "calificacion", "emitida", "vence", "estado_display")
    list_filter = ("curso", "revocada", "persona__empresa")
    search_fields = ("folio", "persona__nombre", "persona__apellido_paterno", "persona__curp")
    readonly_fields = ("folio", "persona", "curso", "intento", "calificacion", "emitida", "vence", "revocada_por")
    actions = ["reenviar_qr", "reenviar_qr_nuevo"]

    @admin.display(description="Empresa")
    def empresa(self, obj):
        return obj.persona.empresa

    @admin.display(description="Estado")
    def estado_display(self, obj):
        return obj.estado().label

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if "revocada" in form.changed_data and obj.revocada:
            obj.revocada_por = request.user
        super().save_model(request, obj, form, change)

    def _reenviar(self, request, queryset, rotar):
        enviados = 0
        for cert in queryset:
            if cert.vigente:
                services.reenviar_certificacion(cert, rotar=rotar)
                enviados += 1
        self.message_user(request, f"QR reenviado a {enviados} persona(s).", messages.SUCCESS)

    @admin.action(description="Reenviar QR por correo")
    def reenviar_qr(self, request, queryset):
        self._reenviar(request, queryset, rotar=False)

    @admin.action(description="Generar QR nuevo (invalida el anterior) y reenviar")
    def reenviar_qr_nuevo(self, request, queryset):
        self._reenviar(request, queryset, rotar=True)
