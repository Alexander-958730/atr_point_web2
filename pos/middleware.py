from .models import Usuarios

class UsuarioMiddleware:
    """
    Middleware para cargar el usuario actual en cada request
    desde la sesión del usuario.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Cargar usuario desde la sesión
        usuario_id = request.session.get('usuario_id')
        
        if usuario_id:
            try:
                request.usuario_actual = Usuarios.objects.get(id=usuario_id)
            except Usuarios.DoesNotExist:
                request.usuario_actual = None
        else:
            request.usuario_actual = None
        
        response = self.get_response(request)
        return response