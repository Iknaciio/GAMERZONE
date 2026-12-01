from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse


class Categoria(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.TextField("descripción", blank=True)
    icono = models.CharField("icono (Bootstrap Icons)", max_length=40, default="bi-controller",
                             help_text="Ej: bi-headset, bi-keyboard, bi-mouse")

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Marca(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    pais = models.CharField("país de origen", max_length=60, blank=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


sku_validator = RegexValidator(
    regex=r"^[A-Z]{2,4}-\d{3,5}$",
    message="El SKU debe tener el formato AAA-0000 (ej: HDS-001).",
)


class Producto(models.Model):
    nombre = models.CharField(max_length=120)
    sku = models.CharField("SKU", max_length=12, unique=True, validators=[sku_validator])
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="productos")
    marca = models.ForeignKey(Marca, on_delete=models.PROTECT, related_name="productos")
    imagen = models.ImageField("imagen del producto", upload_to="productos/", blank=True)
    descripcion = models.TextField("descripción", blank=True)
    precio = models.PositiveIntegerField("precio (CLP)", validators=[MinValueValidator(1)])
    stock = models.PositiveIntegerField(default=0)
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    STOCK_BAJO = 5

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(fields=["nombre", "marca"], name="producto_unico_por_marca"),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.sku})"

    def get_absolute_url(self):
        return reverse("tienda:producto_detalle", args=[self.pk])

    @property
    def stock_bajo(self):
        return self.stock <= self.STOCK_BAJO


class Pedido(models.Model):
    PENDIENTE, PAGADO, ENVIADO, ENTREGADO, CANCELADO = (
        "pendiente", "pagado", "enviado", "entregado", "cancelado")
    ESTADOS = [
        (PENDIENTE, "Pendiente"),
        (PAGADO, "Pagado"),
        (ENVIADO, "Enviado"),
        (ENTREGADO, "Entregado"),
        (CANCELADO, "Cancelado"),
    ]
    # Regla de negocio: solo se permiten estos cambios de estado
    TRANSICIONES = {
        PENDIENTE: [PAGADO, CANCELADO],
        PAGADO: [ENVIADO, CANCELADO],
        ENVIADO: [ENTREGADO],
        ENTREGADO: [],
        CANCELADO: [],
    }
    COLORES = {PENDIENTE: "warning", PAGADO: "info", ENVIADO: "primary",
               ENTREGADO: "success", CANCELADO: "danger"}

    cliente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pedidos")
    estado = models.CharField(max_length=10, choices=ESTADOS, default=PENDIENTE)
    direccion = models.CharField("dirección de despacho", max_length=200)
    total = models.PositiveIntegerField(default=0)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return f"Pedido #{self.pk}"

    def get_absolute_url(self):
        return reverse("tienda:pedido_detalle", args=[self.pk])

    @property
    def color(self):
        return self.COLORES.get(self.estado, "secondary")

    def siguientes_estados(self):
        return [(e, dict(self.ESTADOS)[e]) for e in self.TRANSICIONES[self.estado]]

    def recalcular_total(self):
        self.total = sum(d.subtotal for d in self.detalles.all())
        self.save(update_fields=["total"])


class DetallePedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="detalles")
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    precio_unitario = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.cantidad} x {self.producto.nombre}"

    @property
    def subtotal(self):
        return self.cantidad * self.precio_unitario


class Historial(models.Model):
    CREAR, EDITAR, ELIMINAR, ESTADO, ACCESO = "crear", "editar", "eliminar", "estado", "acceso"
    ACCIONES = [
        (CREAR, "Creación"),
        (EDITAR, "Modificación"),
        (ELIMINAR, "Eliminación"),
        (ESTADO, "Cambio de estado"),
        (ACCESO, "Acceso"),
    ]
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="historial")
    accion = models.CharField("operación", max_length=10, choices=ACCIONES)
    entidad = models.CharField(max_length=40)
    descripcion = models.CharField("descripción", max_length=250)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name_plural = "historial"

    def __str__(self):
        return f"{self.fecha:%d/%m/%Y %H:%M} - {self.descripcion}"

    @classmethod
    def registrar(cls, usuario, accion, entidad, descripcion):
        return cls.objects.create(
            usuario=usuario if getattr(usuario, "is_authenticated", False) else None,
            accion=accion, entidad=entidad, descripcion=descripcion[:250],
        )
