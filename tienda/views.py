import csv
import io
import json
from datetime import timedelta

import qrcode
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, ProtectedError, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, ListView, UpdateView
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from accounts.models import Perfil
from accounts.permisos import RolRequeridoMixin, es_staff_tienda, rol_de, rol_requerido

from .forms import (CategoriaForm, CheckoutForm, MarcaForm, PedidoDireccionForm, ProductoForm,
                    ReporteForm)
from .models import Categoria, DetallePedido, Historial, Marca, Pedido, Producto

User = get_user_model()

STAFF = (Perfil.ADMIN, Perfil.VENDEDOR)
MAX_POR_LINEA = 10  # regla de negocio: máximo de unidades de un mismo producto por pedido


def error_403(request, exception=None):
    return render(request, "403.html", status=403)


# --------------------------------------------------------------------------- Inicio y catálogo
def inicio(request):
    destacados = Producto.objects.filter(activo=True, stock__gt=0).select_related("categoria", "marca")
    return render(request, "tienda/inicio.html", {
        "destacados": destacados.order_by("-creado")[:8],
        "categorias": Categoria.objects.annotate(n=Count("productos")),
    })


def catalogo(request):
    """RF09: búsqueda, filtros, orden y paginación."""
    productos = Producto.objects.select_related("categoria", "marca")
    if not es_staff_tienda(request.user):
        productos = productos.filter(activo=True)

    q = request.GET.get("q", "").strip()
    categoria = request.GET.get("categoria", "")
    marca = request.GET.get("marca", "")
    precio_max = request.GET.get("precio_max", "")
    disponibles = request.GET.get("disponibles")
    orden = request.GET.get("orden", "nombre")

    if q:
        productos = productos.filter(Q(nombre__icontains=q) | Q(sku__icontains=q) | Q(descripcion__icontains=q))
    if categoria.isdigit():
        productos = productos.filter(categoria_id=categoria)
    if marca.isdigit():
        productos = productos.filter(marca_id=marca)
    if precio_max.isdigit():
        productos = productos.filter(precio__lte=int(precio_max))
    if disponibles:
        productos = productos.filter(stock__gt=0)
    ordenes = {"nombre": "nombre", "precio": "precio", "-precio": "-precio", "reciente": "-creado", "stock": "stock"}
    productos = productos.order_by(ordenes.get(orden, "nombre"))

    page = Paginator(productos, 8).get_page(request.GET.get("page"))
    return render(request, "tienda/catalogo.html", {
        "page": page, "categorias": Categoria.objects.all(), "marcas": Marca.objects.all(),
        "f": {"q": q, "categoria": categoria, "marca": marca, "precio_max": precio_max,
              "disponibles": disponibles, "orden": orden},
        "total": productos.count(),
    })


def producto_detalle(request, pk):
    producto = get_object_or_404(Producto.objects.select_related("categoria", "marca"), pk=pk)
    if not producto.activo and not es_staff_tienda(request.user):
        raise PermissionDenied
    relacionados = Producto.objects.filter(categoria=producto.categoria, activo=True).exclude(pk=pk)[:4]
    return render(request, "tienda/producto_detalle.html", {"p": producto, "relacionados": relacionados})


def _png_qr(texto, box_size=8):
    img = qrcode.make(texto, box_size=box_size, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def producto_qr(request, pk):
    """RF15: código QR que apunta a la ficha del producto."""
    producto = get_object_or_404(Producto, pk=pk)
    url = request.build_absolute_uri(producto.get_absolute_url())
    return HttpResponse(_png_qr(url).getvalue(), content_type="image/png")


# --------------------------------------------------------------------------- CRUD genérico
class CrudBase(RolRequeridoMixin):
    entidad = ""
    roles_permitidos = STAFF
    template_name = "tienda/form_generico.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titulo"] = self.titulo
        ctx["volver"] = self.success_url
        return ctx


class CrearMixin(CrudBase, CreateView):
    def form_valid(self, form):
        resp = super().form_valid(form)
        Historial.registrar(self.request.user, Historial.CREAR, self.entidad, f"Creó {self.entidad.lower()}: {self.object}")
        messages.success(self.request, f"{self.entidad} creado correctamente.")
        return resp


class EditarMixin(CrudBase, UpdateView):
    def form_valid(self, form):
        resp = super().form_valid(form)
        Historial.registrar(self.request.user, Historial.EDITAR, self.entidad, f"Modificó {self.entidad.lower()}: {self.object}")
        messages.success(self.request, f"{self.entidad} actualizado correctamente.")
        return resp


class EliminarMixin(CrudBase, DeleteView):
    template_name = "tienda/confirmar_eliminar.html"
    roles_permitidos = (Perfil.ADMIN,)  # solo el administrador elimina

    def form_valid(self, form):
        obj = self.get_object()
        nombre = str(obj)
        try:
            obj.delete()
        except ProtectedError:
            messages.error(self.request, f"No se puede eliminar «{nombre}» porque tiene registros asociados "
                                         f"(productos o pedidos). Puedes desactivarlo en su lugar.")
            return redirect(self.success_url)
        Historial.registrar(self.request.user, Historial.ELIMINAR, self.entidad, f"Eliminó {self.entidad.lower()}: {nombre}")
        messages.success(self.request, f"{self.entidad} eliminado.")
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titulo"] = f"Eliminar {self.entidad.lower()}"
        return ctx


# Productos
class ProductoCrear(CrearMixin):
    model, form_class, entidad = Producto, ProductoForm, "Producto"
    titulo = "Nuevo producto"
    success_url = reverse_lazy("tienda:catalogo")


class ProductoEditar(EditarMixin):
    model, form_class, entidad = Producto, ProductoForm, "Producto"
    titulo = "Editar producto"
    success_url = reverse_lazy("tienda:catalogo")


class ProductoEliminar(EliminarMixin):
    model, entidad = Producto, "Producto"
    success_url = reverse_lazy("tienda:catalogo")


# Categorías
class CategoriaLista(RolRequeridoMixin, ListView):
    roles_permitidos = STAFF
    model = Categoria
    template_name = "tienda/categoria_lista.html"

    def get_queryset(self):
        return Categoria.objects.annotate(n=Count("productos"))


class CategoriaCrear(CrearMixin):
    model, form_class, entidad = Categoria, CategoriaForm, "Categoría"
    titulo = "Nueva categoría"
    success_url = reverse_lazy("tienda:categorias")


class CategoriaEditar(EditarMixin):
    model, form_class, entidad = Categoria, CategoriaForm, "Categoría"
    titulo = "Editar categoría"
    success_url = reverse_lazy("tienda:categorias")


class CategoriaEliminar(EliminarMixin):
    model, entidad = Categoria, "Categoría"
    success_url = reverse_lazy("tienda:categorias")


# Marcas
class MarcaLista(RolRequeridoMixin, ListView):
    roles_permitidos = STAFF
    model = Marca
    template_name = "tienda/marca_lista.html"

    def get_queryset(self):
        return Marca.objects.annotate(n=Count("productos"))


class MarcaCrear(CrearMixin):
    model, form_class, entidad = Marca, MarcaForm, "Marca"
    titulo = "Nueva marca"
    success_url = reverse_lazy("tienda:marcas")


class MarcaEditar(EditarMixin):
    model, form_class, entidad = Marca, MarcaForm, "Marca"
    titulo = "Editar marca"
    success_url = reverse_lazy("tienda:marcas")


class MarcaEliminar(EliminarMixin):
    model, entidad = Marca, "Marca"
    success_url = reverse_lazy("tienda:marcas")


# --------------------------------------------------------------------------- Carrito y compra
def _lineas_carrito(request):
    carrito = request.session.get("carrito", {})
    productos = Producto.objects.filter(pk__in=carrito.keys()).select_related("marca", "categoria")
    lineas, total = [], 0
    for p in productos:
        cant = carrito[str(p.pk)]
        sub = cant * p.precio
        total += sub
        lineas.append({"producto": p, "cantidad": cant, "subtotal": sub})
    return lineas, total


@require_POST
def carrito_agregar(request, pk):
    producto = get_object_or_404(Producto, pk=pk, activo=True)
    try:
        cantidad = int(request.POST.get("cantidad", 1))
    except ValueError:
        cantidad = 0
    carrito = request.session.get("carrito", {})
    actual = carrito.get(str(pk), 0)
    nueva = actual + cantidad

    if cantidad < 1:
        messages.error(request, "La cantidad debe ser al menos 1.")
    elif nueva > MAX_POR_LINEA:
        messages.error(request, f"Puedes comprar como máximo {MAX_POR_LINEA} unidades de un mismo producto por pedido.")
    elif nueva > producto.stock:
        messages.error(request, f"Stock insuficiente: solo quedan {producto.stock} unidades de «{producto.nombre}».")
    else:
        carrito[str(pk)] = nueva
        request.session["carrito"] = carrito
        messages.success(request, f"«{producto.nombre}» agregado al carrito.")
    return redirect(request.POST.get("next") or "tienda:carrito")


@require_POST
def carrito_quitar(request, pk):
    carrito = request.session.get("carrito", {})
    carrito.pop(str(pk), None)
    request.session["carrito"] = carrito
    messages.info(request, "Producto quitado del carrito.")
    return redirect("tienda:carrito")


@login_required
def carrito_ver(request):
    """Muestra el carrito y registra la compra (checkout)."""
    lineas, total = _lineas_carrito(request)
    inicial = {"direccion": request.user.perfil.direccion}
    form = CheckoutForm(request.POST or None, initial=inicial)

    if request.method == "POST" and lineas and form.is_valid():
        try:
            with transaction.atomic():
                pedido = Pedido.objects.create(cliente=request.user, direccion=form.cleaned_data["direccion"])
                for linea in lineas:
                    # Bloqueo de fila para evitar vender stock que ya no existe
                    p = Producto.objects.select_for_update().get(pk=linea["producto"].pk)
                    if not p.activo or linea["cantidad"] > p.stock:
                        raise ValueError(f"Stock insuficiente para «{p.nombre}» (disponible: {p.stock}).")
                    p.stock = F("stock") - linea["cantidad"]
                    p.save(update_fields=["stock"])
                    DetallePedido.objects.create(pedido=pedido, producto=p, cantidad=linea["cantidad"],
                                                 precio_unitario=p.precio)
                pedido.recalcular_total()
        except ValueError as e:
            messages.error(request, str(e))
            return redirect("tienda:carrito")

        Historial.registrar(request.user, Historial.CREAR, "Pedido", f"Creó el pedido #{pedido.pk} por ${pedido.total:,}".replace(",", "."))
        request.session["carrito"] = {}
        if request.user.email:
            send_mail(
                f"GamerZone - Pedido #{pedido.pk} recibido",
                f"Hola {request.user.first_name or request.user.username}, recibimos tu pedido #{pedido.pk} "
                f"por ${pedido.total:,}. Estado: {pedido.get_estado_display()}.".replace(",", "."),
                None, [request.user.email], fail_silently=True,
            )
        messages.success(request, f"¡Pedido #{pedido.pk} creado con éxito!")
        return redirect(pedido)

    return render(request, "tienda/carrito.html", {"lineas": lineas, "total": total, "form": form})


# --------------------------------------------------------------------------- Pedidos y estados
def _pedidos_visibles(user):
    base = Pedido.objects.select_related("cliente")
    return base if es_staff_tienda(user) else base.filter(cliente=user)


@login_required
def pedido_lista(request):
    pedidos = _pedidos_visibles(request.user)
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "")
    if q:
        filtro = Q(cliente__username__icontains=q) | Q(cliente__first_name__icontains=q) | Q(cliente__last_name__icontains=q)
        if q.lstrip("#").isdigit():
            filtro |= Q(pk=int(q.lstrip("#")))
        pedidos = pedidos.filter(filtro)
    if estado in dict(Pedido.ESTADOS):
        pedidos = pedidos.filter(estado=estado)
    page = Paginator(pedidos, 10).get_page(request.GET.get("page"))
    return render(request, "tienda/pedido_lista.html", {"page": page, "estados": Pedido.ESTADOS,
                                                       "f": {"q": q, "estado": estado}})


def _obtener_pedido(request, pk):
    pedido = get_object_or_404(Pedido.objects.select_related("cliente").prefetch_related("detalles__producto"), pk=pk)
    if not es_staff_tienda(request.user) and pedido.cliente_id != request.user.id:
        raise PermissionDenied
    return pedido


@login_required
def pedido_detalle(request, pk):
    pedido = _obtener_pedido(request, pk)
    if es_staff_tienda(request.user):
        siguientes = pedido.siguientes_estados()
    else:  # el cliente solo puede cancelar mientras esté pendiente
        siguientes = [("cancelado", "Cancelado")] if pedido.estado == Pedido.PENDIENTE else []
    return render(request, "tienda/pedido_detalle.html", {"pedido": pedido, "siguientes": siguientes})


@login_required
@require_POST
def pedido_estado(request, pk):
    """RF10: cambio de estado respetando las transiciones permitidas."""
    pedido = _obtener_pedido(request, pk)
    nuevo = request.POST.get("estado")
    permitido = nuevo in Pedido.TRANSICIONES[pedido.estado]
    if not es_staff_tienda(request.user):
        permitido = permitido and nuevo == Pedido.CANCELADO

    if not permitido:
        messages.error(request, "Ese cambio de estado no está permitido.")
        return redirect(pedido)

    with transaction.atomic():
        anterior = pedido.get_estado_display()
        if nuevo == Pedido.CANCELADO:  # devuelve el stock
            for d in pedido.detalles.select_related("producto"):
                Producto.objects.filter(pk=d.producto_id).update(stock=F("stock") + d.cantidad)
        pedido.estado = nuevo
        pedido.save(update_fields=["estado", "actualizado"])
        Historial.registrar(request.user, Historial.ESTADO, "Pedido",
                            f"Pedido #{pedido.pk}: {anterior} → {pedido.get_estado_display()}")
    messages.success(request, f"El pedido #{pedido.pk} ahora está «{pedido.get_estado_display()}».")
    return redirect(pedido)


@login_required
def pedido_editar(request, pk):
    pedido = _obtener_pedido(request, pk)
    if pedido.estado != Pedido.PENDIENTE:
        messages.error(request, "Solo se puede modificar la dirección de pedidos pendientes.")
        return redirect(pedido)
    form = PedidoDireccionForm(request.POST or None, instance=pedido)
    if request.method == "POST" and form.is_valid():
        form.save()
        Historial.registrar(request.user, Historial.EDITAR, "Pedido", f"Modificó la dirección del pedido #{pedido.pk}")
        messages.success(request, "Dirección actualizada.")
        return redirect(pedido)
    return render(request, "tienda/form_generico.html", {"form": form, "titulo": f"Editar pedido #{pedido.pk}",
                                                         "volver": pedido.get_absolute_url()})


@rol_requerido(Perfil.ADMIN)
@require_POST
def pedido_eliminar(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    if pedido.estado != Pedido.CANCELADO:
        messages.error(request, "Solo se pueden eliminar pedidos cancelados.")
        return redirect(pedido)
    numero = pedido.pk
    pedido.delete()
    Historial.registrar(request.user, Historial.ELIMINAR, "Pedido", f"Eliminó el pedido #{numero}")
    messages.success(request, f"Pedido #{numero} eliminado.")
    return redirect("tienda:pedidos")


@login_required
def pedido_comprobante(request, pk):
    """RF15: comprobante en PDF con código QR."""
    pedido = _obtener_pedido(request, pk)
    resp = HttpResponse(content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="comprobante-{pedido.pk}.pdf"'
    c = canvas.Canvas(resp, pagesize=A4)
    w, h = A4

    c.setFillColor(colors.HexColor("#0b0b14"))
    c.rect(0, h - 90, w, 90, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#00e5ff"))
    c.setFont("Helvetica-Bold", 24)
    c.drawString(40, h - 55, "GAMERZONE")
    c.setFillColor(colors.white)
    c.setFont("Helvetica", 11)
    c.drawString(40, h - 75, "Comprobante de pedido")

    c.setFillColor(colors.black)
    y = h - 130
    c.setFont("Helvetica-Bold", 14)
    c.drawString(40, y, f"Pedido #{pedido.pk}")
    c.setFont("Helvetica", 11)
    y -= 22
    c.drawString(40, y, f"Cliente: {pedido.cliente.get_full_name() or pedido.cliente.username}")
    y -= 16
    c.drawString(40, y, f"Fecha: {timezone.localtime(pedido.creado):%d/%m/%Y %H:%M}")
    y -= 16
    c.drawString(40, y, f"Estado: {pedido.get_estado_display()}")
    y -= 16
    c.drawString(40, y, f"Despacho: {pedido.direccion}")

    y -= 35
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor("#e9e9f5"))
    c.rect(40, y - 5, w - 80, 20, fill=1, stroke=0)
    c.setFillColor(colors.black)
    c.drawString(45, y, "Producto")
    c.drawRightString(340, y, "Cant.")
    c.drawRightString(430, y, "Precio")
    c.drawRightString(w - 45, y, "Subtotal")
    c.setFont("Helvetica", 10)
    for d in pedido.detalles.all():
        y -= 20
        c.drawString(45, y, d.producto.nombre[:50])
        c.drawRightString(340, y, str(d.cantidad))
        c.drawRightString(430, y, f"${d.precio_unitario:,}".replace(",", "."))
        c.drawRightString(w - 45, y, f"${d.subtotal:,}".replace(",", "."))
    y -= 30
    c.setFont("Helvetica-Bold", 13)
    c.drawRightString(w - 45, y, f"TOTAL: ${pedido.total:,}".replace(",", "."))

    qr = ImageReader(_png_qr(request.build_absolute_uri(pedido.get_absolute_url())))
    c.drawImage(qr, 40, 60, width=110, height=110)
    c.setFont("Helvetica", 8)
    c.drawString(40, 50, "Escanea para ver el pedido en línea")
    c.showPage()
    c.save()
    return resp


# --------------------------------------------------------------------------- Dashboard
@login_required
def dashboard(request):
    """RF08: indicadores, gráficos y actividad reciente, todo desde la base de datos."""
    user = request.user
    staff = es_staff_tienda(user)
    pedidos = Pedido.objects.all() if staff else Pedido.objects.filter(cliente=user)
    validos = pedidos.exclude(estado=Pedido.CANCELADO)

    if staff:
        indicadores = [
            ("Ventas totales", "$" + f"{validos.aggregate(t=Sum('total'))['t'] or 0:,}".replace(",", "."), "bi-cash-coin", "cyan"),
            ("Pedidos pendientes", pedidos.filter(estado=Pedido.PENDIENTE).count(), "bi-hourglass-split", "yellow"),
            ("Productos activos", Producto.objects.filter(activo=True).count(), "bi-box-seam", "purple"),
            ("Stock bajo (≤5)", Producto.objects.filter(activo=True, stock__lte=Producto.STOCK_BAJO).count(), "bi-exclamation-triangle", "red"),
            ("Clientes registrados", User.objects.filter(perfil__rol=Perfil.CLIENTE).count(), "bi-people", "green"),
        ]
    else:
        indicadores = [
            ("Mis pedidos", pedidos.count(), "bi-bag", "cyan"),
            ("Pendientes", pedidos.filter(estado=Pedido.PENDIENTE).count(), "bi-hourglass-split", "yellow"),
            ("Total gastado", "$" + f"{validos.aggregate(t=Sum('total'))['t'] or 0:,}".replace(",", "."), "bi-cash-coin", "green"),
            ("Productos disponibles", Producto.objects.filter(activo=True, stock__gt=0).count(), "bi-box-seam", "purple"),
        ]

    por_estado = {e: 0 for e, _ in Pedido.ESTADOS}
    for fila in pedidos.values("estado").annotate(n=Count("id")):
        por_estado[fila["estado"]] = fila["n"]
    grafico_estados = {"labels": [n for _, n in Pedido.ESTADOS], "data": list(por_estado.values())}

    ventas_cat = {"labels": [], "data": []}
    if staff:
        filas = (DetallePedido.objects.exclude(pedido__estado=Pedido.CANCELADO)
                 .values("producto__categoria__nombre")
                 .annotate(t=Sum(F("cantidad") * F("precio_unitario"))).order_by("-t"))
        ventas_cat = {"labels": [f["producto__categoria__nombre"] for f in filas], "data": [f["t"] for f in filas]}

    historial = Historial.objects.select_related("usuario").exclude(accion=Historial.ACCESO)
    if rol_de(user) != Perfil.ADMIN:
        historial = historial.filter(usuario=user)

    return render(request, "tienda/dashboard.html", {
        "indicadores": indicadores,
        "recientes": pedidos.select_related("cliente")[:5],
        "actividad": historial[:6],
        "grafico_estados": grafico_estados,
        "ventas_cat": ventas_cat,
        "staff": staff,
        "bajo_stock": Producto.objects.filter(activo=True, stock__lte=Producto.STOCK_BAJO).order_by("stock")[:5] if staff else [],
    })


# --------------------------------------------------------------------------- Reportes
def _filtrar_reporte(form):
    lineas = (DetallePedido.objects.select_related("pedido", "pedido__cliente", "producto", "producto__categoria")
              .order_by("-pedido__creado", "pedido_id"))
    if form.is_valid():
        d = form.cleaned_data
        if d["desde"]:
            lineas = lineas.filter(pedido__creado__date__gte=d["desde"])
        if d["hasta"]:
            lineas = lineas.filter(pedido__creado__date__lte=d["hasta"])
        if d["estado"]:
            lineas = lineas.filter(pedido__estado=d["estado"])
        if d["categoria"]:
            lineas = lineas.filter(producto__categoria=d["categoria"])
    return lineas


COLUMNAS = ["Pedido", "Fecha", "Cliente", "Estado", "Producto", "Categoría", "Cantidad", "Precio unitario", "Subtotal"]


def _fila(d):
    return [d.pedido_id, timezone.localtime(d.pedido.creado).strftime("%d/%m/%Y %H:%M"),
            d.pedido.cliente.username, d.pedido.get_estado_display(), d.producto.nombre,
            d.producto.categoria.nombre, d.cantidad, d.precio_unitario, d.subtotal]


@rol_requerido(*STAFF)
def reporte_ventas(request):
    """RF11: reporte filtrable con exportación a CSV y Excel."""
    form = ReporteForm(request.GET or None)
    lineas = _filtrar_reporte(form)
    formato = request.GET.get("export")

    if formato == "csv":
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="reporte_ventas.csv"'
        resp.write("﻿")  # BOM para que Excel lea bien las tildes
        w = csv.writer(resp, delimiter=";")
        w.writerow(COLUMNAS)
        for d in lineas:
            w.writerow(_fila(d))
        Historial.registrar(request.user, Historial.ACCESO, "Reporte", "Exportó el reporte de ventas a CSV")
        return resp

    if formato == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Ventas"
        ws.append(COLUMNAS)
        for d in lineas:
            ws.append(_fila(d))
        for col, ancho in zip("ABCDEFGHI", (9, 17, 14, 12, 34, 16, 9, 15, 12)):
            ws.column_dimensions[col].width = ancho
        resp = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = 'attachment; filename="reporte_ventas.xlsx"'
        wb.save(resp)
        Historial.registrar(request.user, Historial.ACCESO, "Reporte", "Exportó el reporte de ventas a Excel")
        return resp

    resumen = lineas.aggregate(unidades=Sum("cantidad"), total=Sum(F("cantidad") * F("precio_unitario")))
    resumen["pedidos"] = lineas.values("pedido").distinct().count()
    page = Paginator(lineas, 15).get_page(request.GET.get("page"))
    return render(request, "tienda/reporte.html", {"form": form, "page": page, "resumen": resumen})


# --------------------------------------------------------------------------- Historial
@rol_requerido(*STAFF)
def historial(request):
    """RF12: el administrador ve todo; el vendedor solo sus propias operaciones."""
    registros = Historial.objects.select_related("usuario")
    admin = rol_de(request.user) == Perfil.ADMIN
    if not admin:
        registros = registros.filter(usuario=request.user)

    accion = request.GET.get("accion", "")
    usuario = request.GET.get("usuario", "")
    q = request.GET.get("q", "").strip()
    if accion in dict(Historial.ACCIONES):
        registros = registros.filter(accion=accion)
    if admin and usuario.isdigit():
        registros = registros.filter(usuario_id=usuario)
    if q:
        registros = registros.filter(descripcion__icontains=q)

    page = Paginator(registros, 15).get_page(request.GET.get("page"))
    return render(request, "tienda/historial.html", {
        "page": page, "acciones": Historial.ACCIONES, "admin": admin,
        "usuarios": User.objects.filter(perfil__rol__in=STAFF) if admin else [],
        "f": {"accion": accion, "usuario": usuario, "q": q},
    })
