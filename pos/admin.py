from django.contrib import admin
from .models import Productos, Clientes, Ventas, DetalleVentas, Usuarios, Proveedores, Compras, Cotizaciones, Gastos, NcfSecuencia

admin.site.register(Productos)
admin.site.register(Clientes)
admin.site.register(Ventas)
admin.site.register(DetalleVentas)
admin.site.register(Usuarios)
admin.site.register(Proveedores)
admin.site.register(Compras)
admin.site.register(Cotizaciones)
admin.site.register(Gastos)
admin.site.register(NcfSecuencia)