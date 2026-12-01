from django.contrib import admin

from .models import Categoria, DetallePedido, Historial, Marca, Pedido, Producto

admin.site.register([Categoria, Marca, Producto, Pedido, DetallePedido, Historial])
