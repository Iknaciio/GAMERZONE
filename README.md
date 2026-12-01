# GamerZone 🎮 — Tienda de periféricos gamer (Django)

Proyecto de la **Evaluación Sumativa N4 · Programación Back-End (TI3041)**.
Sistema web de tienda online de audífonos, teclados, mouse, monitores, sillas y accesorios gamer.

**Stack:** Django 5 · Django REST Framework · Bootstrap 5 · Chart.js · SQLite (local) / PostgreSQL (hosting)

---

## Identidad visual y animaciones

La interfaz usa una estética editorial de laboratorio de hardware, con negro, blanco cálido, naranja y durazno; tipografías Space Grotesk e IBM Plex (cargadas desde Google Fonts). El CSS y las microinteracciones están en `static/css/style.css` y `static/js/site.js`; el fondo de partículas, el cursor de escritorio, el indicador de scroll y los reveals de contenido se desactivan con `prefers-reduced-motion`. No se requiere GSAP ni paquetes adicionales.

## Imágenes del catálogo

Las fotos se asocian directamente a cada producto desde **Nuevo producto** o **Editar producto**; el SKU permite identificar el modelo y se recomienda usarlo también en el nombre del archivo (por ejemplo, `HDS-001.jpg`). Las imágenes cargadas se guardan en `media/productos/` y se muestran en las tarjetas y en el detalle del producto. En desarrollo Django sirve estos archivos automáticamente; en producción se debe configurar almacenamiento persistente para medios.

## 1. Instalación y ejecución local

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed             # crea usuarios de prueba, catálogo y pedidos de ejemplo
python manage.py runserver
```
En Windows basta con hacer doble clic en `iniciar.bat`.
Abrir http://127.0.0.1:8000/

Pruebas automáticas (24 tests): `python manage.py test`

## 2. Usuarios de prueba

| Rol | Usuario | Contraseña | Puede hacer |
|---|---|---|---|
| Administrador | `admin` | `admin123` | Todo: CRUD completo y eliminar, usuarios y roles, historial global, reportes |
| Vendedor | `vendedor` | `vendedor123` | Crear/editar productos, categorías y marcas; gestionar estados de pedidos; reportes; su historial. **No** elimina ni gestiona usuarios |
| Cliente | `cliente` / `cliente2` | `cliente123` | Ver catálogo, comprar, ver/cancelar sus pedidos, perfil. No accede a gestión (403) |

Cualquier persona puede registrarse desde *Crear cuenta* (queda como Cliente). El panel `/admin/` de Django también está disponible para `admin`.

## 3. Cumplimiento de requisitos

| Req. | Dónde está |
|---|---|
| RF01 Django | Apps `accounts` y `tienda`; `config/` (ajustes y rutas); plantillas en `templates/` |
| RF02 Modelos (≥4) | `Categoria`, `Marca`, `Producto`, `Pedido`, `DetallePedido`, `Historial` (+ `Perfil`), con FK y `PROTECT` |
| RF03 CRUD | Productos, categorías, marcas y pedidos (crear vía carrito, ver, editar dirección, eliminar) con mensajes de resultado |
| RF04 Validaciones | SKU con formato `AAA-0000`, precio mínimo, nombre+marca único, SKU único, stock ≥ 0. **Reglas de negocio:** (1) no se vende más que el stock y máx. 10 u. por producto; (2) estados con transiciones válidas; (3) cancelar devuelve el stock; (4) no se elimina lo que tiene registros asociados |
| RF05 Autenticación | Login, logout, registro, `login_required` y redirección a login |
| RF06 Roles | 3 roles (`accounts/permisos.py`), validados en servidor → también bloquean acceso por URL directa |
| RF07 Perfil | `/cuentas/perfil/`: datos, edición, cambio de contraseña, rol |
| RF08 Dashboard | `/dashboard/`: 4–5 indicadores desde BD, 2 gráficos (Chart.js), pedidos y actividad recientes |
| RF09 Búsqueda/filtros | Catálogo (texto, categoría, marca, precio, stock, orden) y pedidos; paginación |
| RF10 Estados | Pedido: pendiente → pagado → enviado → entregado (o cancelado) desde la interfaz |
| RF11 Reportes | `/reportes/ventas/` con filtros y exportación a **CSV y Excel** |
| RF12 Historial | `/historial/` (admin ve todo, vendedor lo suyo) con usuario, operación y fecha/hora |
| RF13 API REST | `GET/POST /api/productos/` (ver sección 4) |
| RF14 Hosting | `render.yaml`, `build.sh`, `Procfile`, WhiteNoise, `dj-database-url` (ver sección 5) |
| RF15 Extra | **Código QR** por producto y **comprobante PDF con QR** por pedido; además correo de confirmación de compra |

## 4. API RESTful

Base: `/api/` · Formato JSON · Misma base de datos del sistema web.

| Método | URL | Acceso | Descripción |
|---|---|---|---|
| GET | `/api/productos/` | Público | Lista productos (paginado, 10 por página). Soporta `?search=teclado`, `?ordering=-precio`, `?categoria=2`, `?page=2` |
| POST | `/api/productos/` | Admin / Vendedor | Registra un producto |

Ejemplo POST (autenticación Basic):
```bash
curl -u vendedor:vendedor123 -X POST http://127.0.0.1:8000/api/productos/ \
  -H "Content-Type: application/json" \
  -d '{"nombre":"Mouse Pro X","sku":"MOU-100","categoria":3,"marca":1,"precio":59990,"stock":10,"descripcion":"Mouse inalámbrico"}'
```
Respuesta `201 Created` con el producto en JSON; aparece de inmediato en el catálogo web.
También se puede probar con Postman/Insomnia o con la interfaz navegable de DRF en `/api/productos/`.

## 5. Despliegue en hosting

### Opción A — Render (gratis, recomendada)
1. Subir este proyecto a un repositorio de GitHub.
2. En https://render.com → **New → Blueprint** → elegir el repositorio. Render lee `render.yaml`, crea la base PostgreSQL y el servicio web.
3. Al terminar el build (`build.sh` instala dependencias, ejecuta `collectstatic`, `migrate` y `seed`), la app queda en `https://gamerzone-xxxx.onrender.com`.

### Opción B — PythonAnywhere (gratis)
1. `git clone` del repo en una consola Bash de PythonAnywhere; crear virtualenv: `mkvirtualenv gz --python=python3.12` y `pip install -r requirements.txt`.
2. `python manage.py migrate && python manage.py seed && python manage.py collectstatic`
3. Pestaña **Web → Add a new web app → Manual configuration**. Editar el archivo WSGI:
   ```python
   import os, sys
   sys.path.insert(0, '/home/TU_USUARIO/gamerzone')
   os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
   os.environ['DEBUG'] = 'False'
   os.environ['SECRET_KEY'] = 'una-clave-larga-y-secreta'
   os.environ['ALLOWED_HOSTS'] = 'TU_USUARIO.pythonanywhere.com'
   os.environ['CSRF_TRUSTED_ORIGINS'] = 'https://TU_USUARIO.pythonanywhere.com'
   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```
4. En *Static files* mapear `/static/` → `/home/TU_USUARIO/gamerzone/staticfiles`.

Variables de entorno soportadas: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL`.

## 6. Estructura

```
config/            ajustes, urls, wsgi
accounts/          perfil/rol, login, registro, perfil, usuarios, permisos por rol
tienda/            modelos, vistas, formularios, API (api.py), seed, tests
templates/         base + partials + tienda/ + accounts/
static/css/        estilo gamer
```

## 7. Declaración sobre el uso de inteligencia artificial

Este proyecto fue desarrollado con apoyo de una herramienta de IA (Claude, de Anthropic), permitida en las instrucciones de la evaluación. La IA generó la estructura base y el código, que fue revisado, ejecutado y probado (22 pruebas automáticas). El/la estudiante debe poder explicar cada parte del sistema durante la defensa.

> ✏️ **Completa antes de entregar:** nombre, RUT y la URL del sistema publicado: `https://________`
