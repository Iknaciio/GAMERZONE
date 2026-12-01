from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from tienda.models import Historial

from .forms import CambiarClaveForm, LoginForm, PerfilForm, RegistroForm
from .models import Perfil
from .permisos import rol_requerido
from django.contrib.auth import get_user_model

User = get_user_model()


class IngresarView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def registro(request):
    if request.user.is_authenticated:
        return redirect("tienda:dashboard")
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        Historial.registrar(user, Historial.CREAR, "Usuario", f"Nuevo registro de cliente: {user.username}")
        login(request, user)
        messages.success(request, f"¡Bienvenido a GamerZone, {user.first_name}!")
        return redirect("tienda:dashboard")
    return render(request, "accounts/registro.html", {"form": form})


@login_required
def perfil(request):
    """RF07: ver y modificar datos personales + mostrar el rol."""
    form = PerfilForm(request.POST or None, instance=request.user.perfil)
    if request.method == "POST" and form.is_valid():
        form.save()
        Historial.registrar(request.user, Historial.EDITAR, "Perfil", "Actualizó sus datos personales")
        messages.success(request, "Tu perfil se actualizó correctamente.")
        return redirect("accounts:perfil")
    return render(request, "accounts/perfil.html", {"form": form})


class CambiarClaveView(PasswordChangeView):
    template_name = "accounts/cambiar_clave.html"
    form_class = CambiarClaveForm
    success_url = reverse_lazy("accounts:perfil")

    def form_valid(self, form):
        messages.success(self.request, "Contraseña actualizada correctamente.")
        Historial.registrar(self.request.user, Historial.EDITAR, "Perfil", "Cambió su contraseña")
        return super().form_valid(form)


@rol_requerido(Perfil.ADMIN)
def usuarios(request):
    """Asignación de roles (solo administrador)."""
    lista = User.objects.select_related("perfil").order_by("username")
    return render(request, "accounts/usuarios.html", {"usuarios": lista, "roles": Perfil.ROLES})


@rol_requerido(Perfil.ADMIN)
@require_POST
def cambiar_rol(request, pk):
    usuario = get_object_or_404(User, pk=pk)
    nuevo = request.POST.get("rol")
    if nuevo not in dict(Perfil.ROLES):
        messages.error(request, "Rol no válido.")
    elif usuario == request.user:
        messages.error(request, "No puedes cambiar tu propio rol.")
    else:
        usuario.perfil.rol = nuevo
        usuario.perfil.save()
        Historial.registrar(request.user, Historial.EDITAR, "Usuario",
                            f"Cambió el rol de {usuario.username} a {usuario.perfil.get_rol_display()}")
        messages.success(request, f"Rol de {usuario.username} actualizado.")
    return redirect("accounts:usuarios")
