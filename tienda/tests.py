"""Pruebas automáticas de los requisitos principales. Ejecutar: python manage.py test"""
import json
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Perfil
from tienda.models import Categoria, Historial, Marca, Pedido, Producto

User = get_user_model()


class BaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0)
        cls.producto = Producto.objects.get(sku="HDS-002")


class AccesoYRoles(BaseTest):
    def test_logout_cierra_sesion_por_post(self):
        usuario = User.objects.get(username="cliente")
        self.client.force_login(usuario)

        respuesta = self.client.post(reverse("accounts:logout"))

        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse("_auth_user_id" in self.client.session)
        self.assertEqual(self.client.get(reverse("tienda:dashboard")).status_code, 302)

    def test_paginas_privadas_redirigen_a_login(self):
        for name in ["tienda:dashboard", "tienda:pedidos", "accounts:perfil"]:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn("/cuentas/ingresar/", r.url)

    def test_cliente_no_accede_a_gestion_por_url(self):
        self.client.login(username="cliente", password="cliente123")
        for url in [reverse("tienda:producto_crear"), reverse("tienda:categorias"), reverse("tienda:reporte"),
                    reverse("tienda:historial"), reverse("accounts:usuarios"),
                    reverse("tienda:producto_editar", args=[self.producto.pk])]:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_vendedor_no_elimina_ni_gestiona_usuarios(self):
        self.client.login(username="vendedor", password="vendedor123")
        self.assertEqual(self.client.get(reverse("tienda:producto_crear")).status_code, 200)
        self.assertEqual(self.client.get(reverse("tienda:producto_eliminar", args=[self.producto.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("accounts:usuarios")).status_code, 403)

    def test_admin_accede_a_todo(self):
        self.client.login(username="admin", password="admin123")
        for name in ["tienda:dashboard", "tienda:categorias", "tienda:marcas", "tienda:reporte",
                     "tienda:historial", "accounts:usuarios", "tienda:pedidos", "tienda:catalogo", "tienda:inicio"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_admin_cambia_rol(self):
        self.client.login(username="admin", password="admin123")
        u = User.objects.get(username="cliente2")
        self.client.post(reverse("accounts:cambiar_rol", args=[u.pk]), {"rol": "vendedor"})
        u.perfil.refresh_from_db()
        self.assertEqual(u.perfil.rol, Perfil.VENDEDOR)

    def test_registro_crea_cliente(self):
        r = self.client.post(reverse("accounts:registro"), {
            "username": "nuevo", "first_name": "N", "last_name": "U", "email": "n@u.cl",
            "password1": "ClaveSegura-2026", "password2": "ClaveSegura-2026"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(User.objects.get(username="nuevo").perfil.rol, Perfil.CLIENTE)


class PerfilTests(BaseTest):
    def test_editar_perfil_y_clave(self):
        self.client.login(username="cliente", password="cliente123")
        r = self.client.post(reverse("accounts:perfil"), {
            "first_name": "Carlita", "last_name": "X", "email": "carlita@x.cl", "telefono": "+56 9 8888 7777", "direccion": "Calle Falsa 123, Curicó"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(User.objects.get(username="cliente").first_name, "Carlita")
        r = self.client.post(reverse("accounts:cambiar_clave"), {
            "old_password": "cliente123", "new_password1": "OtraClave-9988", "new_password2": "OtraClave-9988"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.get(username="cliente").check_password("OtraClave-9988"))


class CrudYValidaciones(BaseTest):
    def datos(self, **kw):
        base = {"nombre": "Headset Nuevo", "sku": "HDS-900", "categoria": Categoria.objects.first().pk,
                "marca": Marca.objects.first().pk, "descripcion": "x", "precio": 50000, "stock": 5, "activo": "on"}
        base.update(kw)
        return base

    def test_crud_producto(self):
        self.client.login(username="admin", password="admin123")
        r = self.client.post(reverse("tienda:producto_crear"), self.datos())
        self.assertEqual(r.status_code, 302)
        p = Producto.objects.get(sku="HDS-900")
        self.client.post(reverse("tienda:producto_editar", args=[p.pk]), self.datos(precio=60000))
        p.refresh_from_db()
        self.assertEqual(p.precio, 60000)
        self.client.post(reverse("tienda:producto_eliminar", args=[p.pk]))
        self.assertFalse(Producto.objects.filter(pk=p.pk).exists())
        acciones = set(Historial.objects.filter(entidad="Producto").values_list("accion", flat=True))
        self.assertTrue({"crear", "editar", "eliminar"} <= acciones)

    def test_subir_imagen_producto(self):
        self.client.login(username="admin", password="admin123")
        imagen_bytes = BytesIO()
        Image.new("RGB", (2, 2), color="cyan").save(imagen_bytes, format="PNG")

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            imagen = SimpleUploadedFile("HDS-900.png", imagen_bytes.getvalue(), content_type="image/png")
            respuesta = self.client.post(reverse("tienda:producto_crear"), self.datos(imagen=imagen))

            self.assertEqual(respuesta.status_code, 302)
            producto = Producto.objects.get(sku="HDS-900")
            self.assertTrue(producto.imagen.name.startswith("productos/"))
            self.assertTrue(producto.imagen.storage.exists(producto.imagen.name))
            self.assertContains(
                self.client.get(reverse("tienda:producto_detalle", args=[producto.pk])),
                f'src="{producto.imagen.url}"',
            )

    def test_validaciones(self):
        self.client.login(username="admin", password="admin123")
        for kw in [{"sku": "mal sku"}, {"precio": 10}, {"sku": "HDS-001"}, {"stock": -1}, {"nombre": "ab"}]:
            r = self.client.post(reverse("tienda:producto_crear"), self.datos(**kw))
            self.assertEqual(r.status_code, 200, kw)  # vuelve al formulario con errores
        n = Producto.objects.get(sku="HDS-002")
        r = self.client.post(reverse("tienda:producto_crear"), self.datos(nombre=n.nombre, marca=n.marca.pk))
        self.assertEqual(r.status_code, 200)  # duplicado nombre+marca

    def test_no_elimina_categoria_con_productos(self):
        self.client.login(username="admin", password="admin123")
        c = Categoria.objects.get(nombre="Teclados")
        self.client.post(reverse("tienda:categoria_eliminar", args=[c.pk]))
        self.assertTrue(Categoria.objects.filter(pk=c.pk).exists())


class BusquedaFiltros(BaseTest):
    def test_busqueda_filtro_paginacion(self):
        r = self.client.get(reverse("tienda:catalogo"), {"q": "razer"} )
        self.assertEqual(r.context["total"], 0)  # busca por nombre/sku/desc, no marca
        r = self.client.get(reverse("tienda:catalogo"), {"categoria": Categoria.objects.get(nombre="Mouse").pk})
        self.assertEqual(r.context["total"], 4)
        r = self.client.get(reverse("tienda:catalogo"), {"precio_max": 30000, "disponibles": "1"})
        self.assertTrue(all(p.precio <= 30000 for p in r.context["page"]))
        r = self.client.get(reverse("tienda:catalogo"))
        self.assertEqual(len(r.context["page"]), 8)
        self.assertTrue(r.context["page"].has_next())


class CompraYEstados(BaseTest):
    def comprar(self, cant):
        self.client.post(reverse("tienda:carrito_agregar", args=[self.producto.pk]), {"cantidad": cant})

    def test_flujo_completo(self):
        self.client.login(username="cliente", password="cliente123")
        stock0 = self.producto.stock
        self.comprar(2)
        r = self.client.post(reverse("tienda:carrito"), {"direccion": "Av. Siempre Viva 742, Curicó"})
        self.assertEqual(r.status_code, 302)
        pedido = Pedido.objects.latest("pk")
        self.assertEqual(pedido.total, 2 * self.producto.precio)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, stock0 - 2)
        # el cliente no puede marcar pagado, pero sí cancelar
        self.client.post(reverse("tienda:pedido_estado", args=[pedido.pk]), {"estado": "pagado"})
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, "pendiente")
        # vendedor avanza el estado y no puede saltarse etapas
        self.client.login(username="vendedor", password="vendedor123")
        self.client.post(reverse("tienda:pedido_estado", args=[pedido.pk]), {"estado": "entregado"})
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, "pendiente")
        for e in ["pagado", "enviado", "entregado"]:
            self.client.post(reverse("tienda:pedido_estado", args=[pedido.pk]), {"estado": e})
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, "entregado")
        self.assertTrue(Historial.objects.filter(accion="estado").exists())

    def test_cancelar_devuelve_stock(self):
        self.client.login(username="cliente", password="cliente123")
        stock0 = self.producto.stock
        self.comprar(3)
        self.client.post(reverse("tienda:carrito"), {"direccion": "Av. Siempre Viva 742, Curicó"})
        pedido = Pedido.objects.latest("pk")
        self.client.post(reverse("tienda:pedido_estado", args=[pedido.pk]), {"estado": "cancelado"})
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, stock0)

    def test_reglas_stock_y_maximo(self):
        self.client.login(username="cliente", password="cliente123")
        bajo = Producto.objects.get(sku="MOU-004")  # stock 2
        self.client.post(reverse("tienda:carrito_agregar", args=[bajo.pk]), {"cantidad": 5})
        self.assertEqual(self.client.session.get("carrito", {}), {})
        self.client.post(reverse("tienda:carrito_agregar", args=[self.producto.pk]), {"cantidad": 11})
        self.assertEqual(self.client.session.get("carrito", {}), {})

    def test_cliente_no_ve_pedido_ajeno(self):
        ajeno = Pedido.objects.filter(cliente__username="cliente2").first()
        self.client.login(username="cliente", password="cliente123")
        self.assertEqual(self.client.get(reverse("tienda:pedido_detalle", args=[ajeno.pk])).status_code, 403)

    def test_eliminar_pedido_solo_cancelado_y_admin(self):
        cancelado = Pedido.objects.filter(estado="cancelado").first()
        activo = Pedido.objects.exclude(estado="cancelado").first()
        self.client.login(username="vendedor", password="vendedor123")
        self.assertEqual(self.client.post(reverse("tienda:pedido_eliminar", args=[cancelado.pk])).status_code, 403)
        self.client.login(username="admin", password="admin123")
        self.client.post(reverse("tienda:pedido_eliminar", args=[activo.pk]))
        self.assertTrue(Pedido.objects.filter(pk=activo.pk).exists())
        self.client.post(reverse("tienda:pedido_eliminar", args=[cancelado.pk]))
        self.assertFalse(Pedido.objects.filter(pk=cancelado.pk).exists())


class ReportesHistorialExtras(BaseTest):
    def test_reporte_y_exportaciones(self):
        self.client.login(username="vendedor", password="vendedor123")
        r = self.client.get(reverse("tienda:reporte"), {"estado": "entregado"})
        self.assertEqual(r.status_code, 200)
        csv = self.client.get(reverse("tienda:reporte"), {"estado": "entregado", "export": "csv"})
        self.assertEqual(csv["Content-Type"].split(";")[0], "text/csv")
        filas = csv.content.decode("utf-8-sig").strip().splitlines()
        self.assertEqual(len(filas) - 1, r.context["page"].paginator.count)  # lo exportado = lo mostrado
        x = self.client.get(reverse("tienda:reporte"), {"export": "xlsx"})
        self.assertTrue(x.content.startswith(b"PK"))

    def test_historial_permisos(self):
        self.client.login(username="admin", password="admin123")
        total = self.client.get(reverse("tienda:historial")).context["page"].paginator.count
        self.client.login(username="vendedor", password="vendedor123")
        propio = self.client.get(reverse("tienda:historial")).context["page"].paginator.count
        self.assertGreater(total, 0)
        self.assertLessEqual(propio, total)

    def test_dashboard_indicadores_y_graficos(self):
        self.client.login(username="admin", password="admin123")
        r = self.client.get(reverse("tienda:dashboard"))
        self.assertGreaterEqual(len(r.context["indicadores"]), 4)
        self.assertEqual(sum(r.context["grafico_estados"]["data"]), Pedido.objects.count())
        self.client.login(username="cliente", password="cliente123")
        r = self.client.get(reverse("tienda:dashboard"))
        self.assertEqual(len(r.context["indicadores"]), 4)

    def test_qr_y_pdf(self):
        self.client.login(username="cliente", password="cliente123")
        r = self.client.get(reverse("tienda:producto_qr", args=[self.producto.pk]))
        self.assertTrue(r.content.startswith(b"\x89PNG"))
        pedido = Pedido.objects.filter(cliente__username="cliente").first()
        r = self.client.get(reverse("tienda:pedido_comprobante", args=[pedido.pk]))
        self.assertTrue(r.content.startswith(b"%PDF"))


class ApiTests(BaseTest):
    def test_get_publico_y_post_con_permisos(self):
        r = self.client.get("/api/productos/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("results", r.json())
        payload = {"nombre": "Mouse API", "sku": "MOU-777", "categoria": Categoria.objects.get(nombre="Mouse").pk,
                   "marca": Marca.objects.first().pk, "precio": 25000, "stock": 4}
        self.assertEqual(self.client.post("/api/productos/", payload).status_code, 403)  # anónimo
        self.client.login(username="cliente", password="cliente123")
        self.assertEqual(self.client.post("/api/productos/", payload).status_code, 403)  # cliente
        self.client.login(username="vendedor", password="vendedor123")
        r = self.client.post("/api/productos/", json.dumps(payload), content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r["Content-Type"], "application/json")
        # el dato registrado vía API aparece en el sistema web
        self.assertContains(self.client.get(reverse("tienda:catalogo"), {"q": "Mouse API"}), "Mouse API")
        # validación
        payload["sku"] = "MOU-778"
        payload["precio"] = 5
        self.assertEqual(self.client.post("/api/productos/", payload).status_code, 400)

    def test_basic_auth(self):
        import base64
        cred = base64.b64encode(b"admin:admin123").decode()
        payload = {"nombre": "Via Basic", "sku": "ACC-999", "categoria": Categoria.objects.first().pk,
                   "marca": Marca.objects.first().pk, "precio": 15000, "stock": 1}
        r = self.client.post("/api/productos/", payload, HTTP_AUTHORIZATION=f"Basic {cred}")
        self.assertEqual(r.status_code, 201)
