from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

urlpatterns = [
    # Activacion = definir contrasena por primera vez (mismo mecanismo
    # seguro que "olvide mi contrasena": token de un solo uso con caducidad).
    path(
        "activar/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="cuentas/activar.html",
            success_url=reverse_lazy("cuentas:activada"),
        ),
        name="activar",
    ),
    path(
        "activada/",
        auth_views.PasswordResetCompleteView.as_view(template_name="cuentas/activada.html"),
        name="activada",
    ),
    path(
        "recuperar/",
        auth_views.PasswordResetView.as_view(
            template_name="cuentas/recuperar.html",
            email_template_name="cuentas/correo_recuperar.txt",
            subject_template_name="cuentas/correo_recuperar_asunto.txt",
            success_url=reverse_lazy("cuentas:recuperar_enviado"),
        ),
        name="recuperar",
    ),
    path(
        "recuperar/enviado/",
        auth_views.PasswordResetDoneView.as_view(template_name="cuentas/recuperar_enviado.html"),
        name="recuperar_enviado",
    ),
]
