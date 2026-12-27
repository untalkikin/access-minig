from rest_framework.permissions import BasePermission


class EsAdminMina(BasePermission):
    message = "Solo personal de la mina."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.es_admin_mina)


class EsResponsableEmpresa(BasePermission):
    message = "Solo el responsable de una empresa proveedora."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and hasattr(u, "empresa_responsable"))


class TienePersona(BasePermission):
    """Usuario registrado como persona que se capacita (trabajador o responsable)."""

    message = "Tu cuenta no esta registrada como personal de una empresa."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and hasattr(u, "persona") and u.persona.activo)


class EsGuardia(BasePermission):
    message = "Solo guardias de caseta."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and (u.es_guardia or u.es_admin_mina))
