from django.contrib import admin

from .models import ConfiguracionMina


class AuditoriaAdmin(admin.ModelAdmin):
    """Admin base para modelos que heredan de ClaseModelo."""

    readonly_fields = ("creado", "creado_por", "modificado", "modificado_por")


@admin.register(ConfiguracionMina)
class ConfiguracionMinaAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not ConfiguracionMina.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
