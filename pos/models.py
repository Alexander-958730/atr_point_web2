from django.db import models

class Usuarios(models.Model):
    ROLES = [
        ('admin', 'Administrador'),
        ('vendedor', 'Vendedor'),
        ('cajero', 'Cajero'),
    ]
    
    nombre_usuario = models.CharField(max_length=100, unique=True)
    contrasena = models.CharField(max_length=100)
    nombre_completo = models.CharField(max_length=200)
    rol = models.CharField(max_length=50, choices=ROLES, default='vendedor')
    activo = models.IntegerField(blank=True, null=True, default=1)
    fecha_creacion = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    class Meta:
        db_table = 'usuarios'
    
    def __str__(self):
        return f"{self.nombre_usuario} - {self.rol}"

class Productos(models.Model):
    nombre = models.CharField(max_length=200)
    precio = models.FloatField()
    stock = models.IntegerField()
    codigo_barras = models.CharField(max_length=50, blank=True, null=True)
    stock_minimo = models.IntegerField(blank=True, null=True, default=0)
    precio_costo = models.FloatField(blank=True, null=True)

    class Meta:
        db_table = 'productos'
    
    def __str__(self):
        return self.nombre

class Clientes(models.Model):
    nombre = models.CharField(max_length=200)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    email = models.CharField(max_length=100, blank=True, null=True)
    direccion = models.TextField(blank=True, null=True)
    fecha_registro = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    descuento = models.FloatField(blank=True, null=True, default=0)

    class Meta:
        db_table = 'clientes'
    
    def __str__(self):
        return self.nombre

class Ventas(models.Model):
    folio = models.CharField(max_length=50, blank=True, null=True)
    numero_factura = models.IntegerField(unique=True, blank=True, null=True)  # ← Número secuencial
    cliente = models.ForeignKey(Clientes, on_delete=models.SET_NULL, null=True, blank=True)
    subtotal = models.FloatField(blank=True, null=True)
    itbis = models.FloatField(blank=True, null=True)
    total = models.FloatField(blank=True, null=True)
    tipo_venta = models.CharField(max_length=20, blank=True, null=True)
    forma_pago = models.CharField(max_length=20, blank=True, null=True)
    pagado = models.FloatField(blank=True, null=True, default=0)
    saldo = models.FloatField(blank=True, null=True, default=0)
    fecha = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    usuario = models.ForeignKey(Usuarios, on_delete=models.SET_NULL, null=True, blank=True)
    ncf = models.CharField(max_length=50, blank=True, null=True)
    anulada = models.BooleanField(default=False)  # ← Campo para marcar facturas anuladas

    class Meta:
        db_table = 'ventas'
        ordering = ['-numero_factura']  # Ordenar por número de factura descendente
    
    def __str__(self):
        return f"#{self.numero_factura} - {self.folio} - RD${self.total:.2f}"

class DetalleVentas(models.Model):
    venta = models.ForeignKey(Ventas, on_delete=models.CASCADE)
    producto = models.ForeignKey(Productos, on_delete=models.CASCADE)
    cantidad = models.FloatField()
    precio_unitario = models.FloatField()
    subtotal = models.FloatField()
    ganancia = models.FloatField(blank=True, null=True, default=0)

    class Meta:
        db_table = 'detalle_ventas'

class Cotizaciones(models.Model):
    folio = models.CharField(max_length=50, unique=True, blank=True, null=True)
    cliente = models.ForeignKey(Clientes, on_delete=models.SET_NULL, null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    subtotal = models.FloatField(blank=True, null=True)
    itbis = models.FloatField(blank=True, null=True)
    total = models.FloatField(blank=True, null=True)
    valida_hasta = models.DateField(blank=True, null=True)
    estado = models.CharField(max_length=20, blank=True, null=True, default='activa')

    class Meta:
        db_table = 'cotizaciones'
    
    def __str__(self):
        return f"{self.folio} - {self.estado}"

class DetalleCotizaciones(models.Model):
    cotizacion = models.ForeignKey(Cotizaciones, on_delete=models.CASCADE)
    producto = models.ForeignKey(Productos, on_delete=models.CASCADE)
    cantidad = models.FloatField()
    precio_unitario = models.FloatField()
    subtotal = models.FloatField()

    class Meta:
        db_table = 'detalle_cotizaciones'

class Gastos(models.Model):
    fecha = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    categoria = models.CharField(max_length=100, blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    monto = models.FloatField(blank=True, null=True)
    usuario = models.ForeignKey(Usuarios, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        db_table = 'gastos'
    
    def __str__(self):
        return f"{self.categoria} - RD${self.monto:.2f}"

class NcfSecuencia(models.Model):
    tipo = models.CharField(max_length=50, blank=True, null=True)
    codigo = models.CharField(max_length=10, blank=True, null=True)
    descripcion = models.CharField(max_length=100, blank=True, null=True)
    numero_inicial = models.IntegerField(blank=True, null=True)
    numero_final = models.IntegerField(blank=True, null=True)
    numero_actual = models.IntegerField(blank=True, null=True)
    fecha_carga = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    activo = models.IntegerField(blank=True, null=True, default=1)

    class Meta:
        db_table = 'ncf_secuencia'
    
    def __str__(self):
        return f"{self.descripcion} - {self.codigo}"

# ==================== MÓDULO DE AUDITORÍA ====================
class Auditoria(models.Model):
    ACCIONES = [
        ('VENTA', 'Registrar Venta'),
        ('PRODUCTO_AGREGAR', 'Agregar Producto'),
        ('PRODUCTO_EDITAR', 'Editar Producto'),
        ('PRODUCTO_ELIMINAR', 'Eliminar Producto'),
        ('CLIENTE_AGREGAR', 'Agregar Cliente'),
        ('CLIENTE_EDITAR', 'Editar Cliente'),
        ('CLIENTE_ELIMINAR', 'Eliminar Cliente'),
        ('COTIZACION_CREAR', 'Crear Cotización'),
        ('COTIZACION_CONVERTIR', 'Convertir Cotización'),
        ('COTIZACION_ELIMINAR', 'Eliminar Cotización'),
        ('GASTO_AGREGAR', 'Agregar Gasto'),
        ('GASTO_EDITAR', 'Editar Gasto'),
        ('GASTO_ELIMINAR', 'Eliminar Gasto'),
        ('USUARIO_AGREGAR', 'Agregar Usuario'),
        ('USUARIO_EDITAR', 'Editar Usuario'),
        ('USUARIO_ELIMINAR', 'Eliminar Usuario'),
        ('NCF_CARGAR', 'Cargar NCF'),
        ('BACKUP', 'Crear Backup'),
        ('LOGIN', 'Inicio de Sesión'),
        ('LOGOUT', 'Cierre de Sesión'),
        ('DEVOLUCION', 'Devolución/Anulación'),
    ]
    
    usuario = models.ForeignKey('Usuarios', on_delete=models.SET_NULL, null=True, blank=True)
    accion = models.CharField(max_length=50, choices=ACCIONES)
    detalles = models.TextField(blank=True, null=True)
    ip = models.GenericIPAddressField(blank=True, null=True)
    fecha = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'auditoria'
        ordering = ['-fecha']
        verbose_name = 'Auditoría'
        verbose_name_plural = 'Auditorías'
    
    def __str__(self):
        return f"{self.fecha} - {self.usuario} - {self.get_accion_display()}"