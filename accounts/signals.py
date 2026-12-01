from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Perfil

User = get_user_model()


@receiver(post_save, sender=User)
def crear_perfil(sender, instance, created, **kwargs):
    """Cada usuario nuevo recibe un perfil. Los superusuarios son administradores."""
    if created:
        rol = Perfil.ADMIN if instance.is_superuser else Perfil.CLIENTE
        Perfil.objects.get_or_create(user=instance, defaults={"rol": rol})


@receiver(user_logged_in)
def registrar_login(sender, request, user, **kwargs):
    from tienda.models import Historial
    Historial.registrar(user, Historial.ACCESO, "Sesión", f"{user.username} inició sesión")


@receiver(user_logged_out)
def registrar_logout(sender, request, user, **kwargs):
    from tienda.models import Historial
    if user:
        Historial.registrar(user, Historial.ACCESO, "Sesión", f"{user.username} cerró sesión")
