from django import forms

from accounts.forms import BootstrapMixin

from .models import Categoria, Marca, Pedido, Producto


class CategoriaForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ("nombre", "descripcion", "icono")
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}


class MarcaForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Marca
        fields = ("nombre", "pais")


class ProductoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Producto
        fields = ("nombre", "sku", "categoria", "marca", "imagen", "descripcion", "precio", "stock", "activo")
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}
        help_texts = {
            "imagen": "Sube la foto de este producto. Puedes usar su SKU como nombre de archivo, por ejemplo HDS-001.jpg.",
        }

    def clean_sku(self):
        return self.cleaned_data["sku"].upper().strip()

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()
        if len(nombre) < 3:
            raise forms.ValidationError("El nombre debe tener al menos 3 caracteres.")
        return nombre

    def clean_precio(self):
        precio = self.cleaned_data["precio"]
        if precio < 1000:
            raise forms.ValidationError("El precio mínimo es $1.000 CLP.")
        return precio

    def clean(self):
        data = super().clean()
        nombre, marca = data.get("nombre"), data.get("marca")
        if nombre and marca:
            dup = Producto.objects.filter(nombre__iexact=nombre, marca=marca).exclude(pk=self.instance.pk)
            if dup.exists():
                raise forms.ValidationError("Ya existe un producto con ese nombre para esa marca.")
        return data


class CheckoutForm(BootstrapMixin, forms.Form):
    direccion = forms.CharField(label="Dirección de despacho", max_length=200, min_length=8)


class PedidoDireccionForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Pedido
        fields = ("direccion",)

    def clean_direccion(self):
        d = self.cleaned_data["direccion"].strip()
        if len(d) < 8:
            raise forms.ValidationError("Ingresa una dirección más completa (mínimo 8 caracteres).")
        return d


class ReporteForm(BootstrapMixin, forms.Form):
    desde = forms.DateField(label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    hasta = forms.DateField(label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    estado = forms.ChoiceField(label="Estado", required=False, choices=[("", "Todos")] + Pedido.ESTADOS)
    categoria = forms.ModelChoiceField(label="Categoría", required=False, queryset=Categoria.objects.all(),
                                       empty_label="Todas")

    def clean(self):
        data = super().clean()
        if data.get("desde") and data.get("hasta") and data["desde"] > data["hasta"]:
            raise forms.ValidationError("La fecha 'desde' no puede ser posterior a 'hasta'.")
        return data
