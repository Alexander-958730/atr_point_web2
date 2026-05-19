import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pos.models import Usuarios
from django.utils import timezone

usuario, creado = Usuarios.objects.get_or_create(
    id=1,
    defaults={
        'nombre_usuario': 'admin',
        'contrasena': 'admin123',
        'nombre_completo': 'Administrador',
        'rol': 'admin',
        'activo': 1,
        'fecha_creacion': timezone.now()
    }
)

if creado:
    print("✅ Usuario admin creado")
else:
    print("✅ Usuario ya existía")