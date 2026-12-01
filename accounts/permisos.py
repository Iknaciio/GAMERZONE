"""Control de acceso por rol (RF06). Funciona también al entrar por URL directa."""
from functools import wraps

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .models import Perfil


def rol_de(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return Perfil.ADMIN
    perfil = getattr(user, "perfil", None)
    return perfil.rol if perfil else Perfil.CLIENTE


def es_staff_tienda(user):
    return rol_de(user) in (Perfil.ADMIN, Perfil.VENDEDOR)


def rol_requerido(*roles):
    """Decorador para vistas de función."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if rol_de(request.user) not in roles:
                raise PermissionDenied
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador


class RolRequeridoMixin(LoginRequiredMixin):
    """Mixin para vistas basadas en clases. Define `roles_permitidos`."""
    roles_permitidos = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.roles_permitidos and rol_de(request.user) not in self.roles_permitidos:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
