from django.contrib import admin

from .models import RegistroAcceso


@admin.register(RegistroAcceso)
class RegistroAccesoAdmin(admin.ModelAdmin):
    list_display = ("momento", "tipo", "resultado", "persona", "empresa", "motivo", "guardia", "caseta")
    list_filter = ("tipo", "resultado", "motivo", "caseta", "momento")
    search_fields = ("persona__nombre", "persona__apellido_paterno", "persona__curp", "certificacion__folio")
    date_hierarchy = "momento"

    @admin.display(description="Empresa")
    def empresa(self, obj):
        return obj.persona.empresa if obj.persona else "-"

    # La bitacora es evidencia: nadie la edita ni la borra.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
