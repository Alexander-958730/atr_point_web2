import os 
import django 
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings') 
django.setup() 
from pos.models import Usuarios 
from django.utils import timezone 
 
admin, creado = Usuarios.objects.get_or_create( 
    nombre_usuario='admin', 
    defaults={'contrasena': 'admin123', 'nombre_completo': 'Administrador', 
    'rol': 'admin', 'activo': 1, 'fecha_creacion': timezone.now()} 
) 
 
vendedor, creado = Usuarios.objects.get_or_create( 
    nombre_usuario='vendedor', 
    defaults={'contrasena': 'vendedor123', 'nombre_completo': 'Vendedor', 
    'rol': 'vendedor', 'activo': 1, 'fecha_creacion': timezone.now()} 
) 
 
cajero, creado = Usuarios.objects.get_or_create( 
    nombre_usuario='cajero', 
    defaults={'contrasena': 'cajero123', 'nombre_completo': 'Cajero', 
    'rol': 'cajero', 'activo': 1, 'fecha_creacion': timezone.now()} 
) 
 
print("Usuarios creados correctamente") 
print("admin - admin123") 
print("vendedor - vendedor123") 
print("cajero - cajero123") 
