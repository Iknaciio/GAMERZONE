from django.urls import path

from .api import ProductoListCreate

urlpatterns = [
    path("productos/", ProductoListCreate.as_view(), name="api_productos"),
]
