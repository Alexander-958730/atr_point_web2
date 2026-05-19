import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pos.models import Clientes

print("Clientes registrados:")
for c in Clientes.objects.all():
    print(f"  ID: {c.id}, Nombre: {c.nombre}, Descuento: {c.descuento or 0}%")