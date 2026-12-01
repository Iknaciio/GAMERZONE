"""RF13 - API RESTful con Django REST Framework."""
from rest_framework import filters, generics, permissions, serializers

from accounts.permisos import es_staff_tienda

from .models import Historial, Producto


class ProductoSerializer(serializers.ModelSerializer):
    categoria_nombre = serializers.CharField(source="categoria.nombre", read_only=True)
    marca_nombre = serializers.CharField(source="marca.nombre", read_only=True)

    class Meta:
        model = Producto
        fields = ["id", "nombre", "sku", "categoria", "categoria_nombre", "marca", "marca_nombre",
                  "descripcion", "precio", "stock", "activo", "creado"]
        read_only_fields = ["id", "creado"]

    def validate_precio(self, value):
        if value < 1000:
            raise serializers.ValidationError("El precio mínimo es 1000 CLP.")
        return value

    def validate_sku(self, value):
        return value.upper().strip()

    def validate(self, data):
        if Producto.objects.filter(nombre__iexact=data.get("nombre", ""), marca=data.get("marca")).exists():
            raise serializers.ValidationError("Ya existe un producto con ese nombre para esa marca.")
        return data


class SoloStaffEscribe(permissions.BasePermission):
    """Cualquiera puede consultar (GET); solo administrador/vendedor pueden registrar (POST)."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_authenticated and es_staff_tienda(request.user)


class ProductoListCreate(generics.ListCreateAPIView):
    """GET /api/productos/  ·  POST /api/productos/"""
    serializer_class = ProductoSerializer
    permission_classes = [SoloStaffEscribe]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["nombre", "sku", "descripcion"]
    ordering_fields = ["precio", "nombre", "stock"]

    def get_queryset(self):
        qs = Producto.objects.select_related("categoria", "marca")
        if not (self.request.user.is_authenticated and es_staff_tienda(self.request.user)):
            qs = qs.filter(activo=True)
        categoria = self.request.query_params.get("categoria")
        if categoria and categoria.isdigit():
            qs = qs.filter(categoria_id=categoria)
        return qs.order_by("id")

    def perform_create(self, serializer):
        producto = serializer.save()
        Historial.registrar(self.request.user, Historial.CREAR, "Producto", f"Creó producto vía API: {producto}")
