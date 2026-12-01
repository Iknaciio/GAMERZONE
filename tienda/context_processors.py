from accounts.permisos import es_staff_tienda, rol_de


def carrito(request):
    items = request.session.get("carrito", {})
    return {
        "carrito_cantidad": sum(items.values()) if items else 0,
        "rol_actual": rol_de(request.user),
        "es_staff": es_staff_tienda(request.user),
    }
