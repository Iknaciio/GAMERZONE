from django.conf import settings
from django.db import models


class Perfil(models.Model):
    ADMIN = "admin"
    VENDEDOR = "vendedor"
    CLIENTE = "cliente"
    ROLES = [
        (ADMIN, "Administrador"),
        (VENDEDOR, "Vendedor"),
        (CLIENTE, "Cliente"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    rol = models.CharField(max_length=10, choices=ROLES, default=CLIENTE)
    telefono = models.CharField(max_length=20, blank=True)
    direccion = models.CharField("dirección", max_length=200, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_rol_display()})"
