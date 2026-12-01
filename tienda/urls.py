from django.urls import path

from . import views as v

app_name = "tienda"

urlpatterns = [
    path("", v.inicio, name="inicio"),
    path("dashboard/", v.dashboard, name="dashboard"),

    # Catálogo y productos
    path("productos/", v.catalogo, name="catalogo"),
    path("productos/nuevo/", v.ProductoCrear.as_view(), name="producto_crear"),
    path("productos/<int:pk>/", v.producto_detalle, name="producto_detalle"),
    path("productos/<int:pk>/editar/", v.ProductoEditar.as_view(), name="producto_editar"),
    path("productos/<int:pk>/eliminar/", v.ProductoEliminar.as_view(), name="producto_eliminar"),
    path("productos/<int:pk>/qr.png", v.producto_qr, name="producto_qr"),

    # Categorías y marcas
    path("categorias/", v.CategoriaLista.as_view(), name="categorias"),
    path("categorias/nueva/", v.CategoriaCrear.as_view(), name="categoria_crear"),
    path("categorias/<int:pk>/editar/", v.CategoriaEditar.as_view(), name="categoria_editar"),
    path("categorias/<int:pk>/eliminar/", v.CategoriaEliminar.as_view(), name="categoria_eliminar"),
    path("marcas/", v.MarcaLista.as_view(), name="marcas"),
    path("marcas/nueva/", v.MarcaCrear.as_view(), name="marca_crear"),
    path("marcas/<int:pk>/editar/", v.MarcaEditar.as_view(), name="marca_editar"),
    path("marcas/<int:pk>/eliminar/", v.MarcaEliminar.as_view(), name="marca_eliminar"),

    # Carrito
    path("carrito/", v.carrito_ver, name="carrito"),
    path("carrito/agregar/<int:pk>/", v.carrito_agregar, name="carrito_agregar"),
    path("carrito/quitar/<int:pk>/", v.carrito_quitar, name="carrito_quitar"),

    # Pedidos
    path("pedidos/", v.pedido_lista, name="pedidos"),
    path("pedidos/<int:pk>/", v.pedido_detalle, name="pedido_detalle"),
    path("pedidos/<int:pk>/editar/", v.pedido_editar, name="pedido_editar"),
    path("pedidos/<int:pk>/estado/", v.pedido_estado, name="pedido_estado"),
    path("pedidos/<int:pk>/eliminar/", v.pedido_eliminar, name="pedido_eliminar"),
    path("pedidos/<int:pk>/comprobante.pdf", v.pedido_comprobante, name="pedido_comprobante"),

    # Reportes e historial
    path("reportes/ventas/", v.reporte_ventas, name="reporte"),
    path("historial/", v.historial, name="historial"),
]
