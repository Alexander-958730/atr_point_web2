import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pos.models import Ventas

print("Asignando números de factura...")
contador = 1
for venta in Ventas.objects.all().order_by('id'):
    if not venta.numero_factura:
        venta.numero_factura = contador
        venta.save()
        print(f"  ✅ Factura #{contador} - Venta ID: {venta.id}")
        contador += 1

print(f"\n📊 Total: {contador - 1} ventas actualizadas")