import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Perfil
from tienda.models import Categoria, DetallePedido, Historial, Marca, Pedido, Producto

User = get_user_model()

CATEGORIAS = [
    ("Audífonos", "bi-headset", "Headsets gamer con micrófono y sonido envolvente"),
    ("Teclados", "bi-keyboard", "Teclados mecánicos y de membrana"),
    ("Mouse", "bi-mouse", "Mouse de alta precisión"),
    ("Monitores", "bi-display", "Monitores de alta tasa de refresco"),
    ("Sillas gamer", "bi-person-workspace", "Sillas ergonómicas para largas sesiones"),
    ("Accesorios", "bi-usb-symbol", "Mousepads, webcams, micrófonos y más"),
]
MARCAS = [("Logitech", "Suiza"), ("Razer", "Estados Unidos"), ("HyperX", "Estados Unidos"),
          ("Corsair", "Estados Unidos"), ("Redragon", "China"), ("ASUS ROG", "Taiwán"), ("SteelSeries", "Dinamarca")]

# nombre, sku, categoría, marca, precio, stock, descripción
PRODUCTOS = [
    ("G Pro X Wireless", "HDS-001", "Audífonos", "Logitech", 189990, 14, "Headset inalámbrico con micrófono Blue VO!CE."),
    ("Cloud II", "HDS-002", "Audífonos", "HyperX", 79990, 22, "Sonido envolvente virtual 7.1, memory foam."),
    ("BlackShark V2", "HDS-003", "Audífonos", "Razer", 99990, 3, "Ligero, micrófono HyperClear y drivers TriForce."),
    ("Arctis Nova 7", "HDS-004", "Audífonos", "SteelSeries", 149990, 9, "Wireless multiplataforma con 38h de batería."),
    ("BlackWidow V4", "TEC-001", "Teclados", "Razer", 169990, 11, "Teclado mecánico con switches verdes y RGB."),
    ("K70 RGB Pro", "TEC-002", "Teclados", "Corsair", 159990, 8, "Mecánico con marco de aluminio y switches Cherry MX."),
    ("Kumara K552", "TEC-003", "Teclados", "Redragon", 34990, 30, "Compacto TKL, switches rojos, iluminación LED."),
    ("Alloy Origins 60", "TEC-004", "Teclados", "HyperX", 89990, 5, "Formato 60% ultra portátil."),
    ("G502 Hero", "MOU-001", "Mouse", "Logitech", 49990, 25, "Sensor Hero 25K, 11 botones programables."),
    ("DeathAdder V3", "MOU-002", "Mouse", "Razer", 74990, 16, "Ergonómico, solo 59 g, sensor óptico Focus Pro."),
    ("Cobra M711", "MOU-003", "Mouse", "Redragon", 17990, 40, "Mouse gamer económico con 10000 DPI."),
    ("Pulsefire Haste", "MOU-004", "Mouse", "HyperX", 54990, 2, "Ultraligero con carcasa tipo panal."),
    ("TUF VG27AQ", "MON-001", "Monitores", "ASUS ROG", 329990, 6, "27\" 2K 165 Hz, 1 ms, G-Sync compatible."),
    ("Curvo 32 Odyssey", "MON-002", "Monitores", "ASUS ROG", 399990, 4, "32\" curvo QHD 144 Hz con HDR."),
    ("Titan Evo", "SIL-001", "Sillas gamer", "Corsair", 289990, 7, "Silla ergonómica con soporte lumbar ajustable."),
    ("Gaming Chair Pro", "SIL-002", "Sillas gamer", "Redragon", 159990, 10, "Reclinable 180°, reposabrazos 4D."),
    ("MM300 Pro", "ACC-001", "Accesorios", "Corsair", 24990, 35, "Mousepad XL de tela con base antideslizante."),
    ("QcK Heavy", "ACC-002", "Accesorios", "SteelSeries", 29990, 18, "Mousepad grueso de microtejido."),
    ("QuadCast S", "ACC-003", "Accesorios", "HyperX", 129990, 0, "Micrófono USB condensador con RGB."),
    ("StreamCam", "ACC-004", "Accesorios", "Logitech", 119990, 12, "Webcam Full HD 60 fps para streaming."),
]


class Command(BaseCommand):
    help = "Carga datos de prueba (usuarios por rol, catálogo y pedidos de ejemplo)."

    @transaction.atomic
    def handle(self, *args, **opts):
        if Producto.objects.exists():
            self.stdout.write(self.style.WARNING("Ya hay datos cargados. Nada que hacer."))
            return

        usuarios = {}
        for username, nombre, apellido, rol, clave in [
            ("admin", "Ada", "Admin", Perfil.ADMIN, "admin123"),
            ("vendedor", "Víctor", "Vendedor", Perfil.VENDEDOR, "vendedor123"),
            ("cliente", "Carla", "Cliente", Perfil.CLIENTE, "cliente123"),
            ("cliente2", "Diego", "Gamer", Perfil.CLIENTE, "cliente123"),
        ]:
            u, _ = User.objects.get_or_create(username=username, defaults={
                "first_name": nombre, "last_name": apellido, "email": f"{username}@gamerzone.test",
                "is_staff": rol == Perfil.ADMIN, "is_superuser": rol == Perfil.ADMIN})
            u.set_password(clave)
            u.save()
            u.perfil.rol = rol
            u.perfil.direccion = "Av. Manso de Velasco 123, Curicó"
            u.perfil.telefono = "+56 9 1234 5678"
            u.perfil.save()
            usuarios[username] = u

        cats = {n: Categoria.objects.create(nombre=n, icono=i, descripcion=d) for n, i, d in CATEGORIAS}
        marcas = {n: Marca.objects.create(nombre=n, pais=p) for n, p in MARCAS}
        productos = [Producto.objects.create(nombre=n, sku=s, categoria=cats[c], marca=marcas[m],
                                             precio=p, stock=st, descripcion=d)
                     for n, s, c, m, p, st, d in PRODUCTOS]

        random.seed(7)
        flujo = [Pedido.PENDIENTE, Pedido.PAGADO, Pedido.ENVIADO, Pedido.ENTREGADO, Pedido.ENTREGADO, Pedido.CANCELADO]
        for i in range(14):
            cliente = usuarios["cliente" if i % 2 == 0 else "cliente2"]
            estado = flujo[i % len(flujo)]
            pedido = Pedido.objects.create(cliente=cliente, direccion=cliente.perfil.direccion, estado=estado)
            for p in random.sample([p for p in productos if p.stock > 3], k=random.randint(1, 3)):
                DetallePedido.objects.create(pedido=pedido, producto=p, cantidad=random.randint(1, 2),
                                             precio_unitario=p.precio)
            pedido.recalcular_total()
            Pedido.objects.filter(pk=pedido.pk).update(creado=timezone.now() - timedelta(days=random.randint(0, 40)))
            Historial.registrar(usuarios["vendedor"], Historial.CREAR, "Pedido", f"Pedido de ejemplo #{pedido.pk}")

        Historial.registrar(usuarios["admin"], Historial.CREAR, "Producto", "Carga inicial del catálogo")
        self.stdout.write(self.style.SUCCESS(
            "Datos cargados. Usuarios: admin/admin123 · vendedor/vendedor123 · cliente/cliente123"))
