from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("ingresar/", views.IngresarView.as_view(), name="login"),
    path("salir/", LogoutView.as_view(), name="logout"),
    path("registro/", views.registro, name="registro"),
    path("perfil/", views.perfil, name="perfil"),
    path("perfil/clave/", views.CambiarClaveView.as_view(), name="cambiar_clave"),
    path("usuarios/", views.usuarios, name="usuarios"),
    path("usuarios/<int:pk>/rol/", views.cambiar_rol, name="cambiar_rol"),
]
