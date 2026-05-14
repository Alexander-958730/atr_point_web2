# This is an auto-generated Django model module.
# You'll have to do the following manually to clean this up:
#   * Rearrange models' order
#   * Make sure each model has one field with primary_key=True
#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior
#   * Remove `managed = False` lines if you wish to allow Django to create, modify, and delete the table
# Feel free to rename the models, but don't rename db_table values or field names.
from django.db import models


class Ajustes(models.Model):
    nombre_negocio = models.TextField(blank=True, null=True)
    rfc = models.TextField(blank=True, null=True)
    telefono = models.TextField(blank=True, null=True)
    direccion = models.TextField(blank=True, null=True)
    iva_porcentaje = models.FloatField(blank=True, null=True)
    logo = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'ajustes'


class Clientes(models.Model):
    nombre = models.TextField()
    telefono = models.TextField(blank=True, null=True)
    email = models.TextField(blank=True, null=True)
    direccion = models.TextField(blank=True, null=True)
    fecha_registro = models.TextField(blank=True, null=True)  # This field type is a guess.

    class Meta:
        managed = False
        db_table = 'clientes'


class CobrosClientes(models.Model):
    cuenta = models.ForeignKey('CuentasPorCobrar', models.DO_NOTHING)
    monto = models.FloatField()
    fecha_cobro = models.TextField(blank=True, null=True)  # This field type is a guess.
    metodo_pago = models.TextField(blank=True, null=True)
    referencia = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'cobros_clientes'


class Compras(models.Model):
    folio = models.TextField(unique=True)
    proveedor = models.ForeignKey('Proveedores', models.DO_NOTHING)
    fecha = models.TextField(blank=True, null=True)  # This field type is a guess.
    subtotal = models.FloatField()
    impuestos = models.FloatField()
    total = models.FloatField()
    tipo_comprobante = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'compras'


class Cotizaciones(models.Model):
    folio = models.TextField(unique=True, blank=True, null=True)
    cliente_id = models.IntegerField(blank=True, null=True)
    fecha = models.TextField(blank=True, null=True)  # This field type is a guess.
    subtotal = models.FloatField(blank=True, null=True)
    itbis = models.FloatField(blank=True, null=True)
    total = models.FloatField(blank=True, null=True)
    valida_hasta = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'cotizaciones'


class CuentasPorCobrar(models.Model):
    venta = models.ForeignKey('Ventas', models.DO_NOTHING)
    cliente = models.ForeignKey(Clientes, models.DO_NOTHING)
    monto_total = models.FloatField()
    monto_pagado = models.FloatField(blank=True, null=True)
    saldo_pendiente = models.FloatField()
    fecha_vencimiento = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'cuentas_por_cobrar'


class CuentasPorPagar(models.Model):
    compra = models.ForeignKey(Compras, models.DO_NOTHING)
    proveedor = models.ForeignKey('Proveedores', models.DO_NOTHING)
    monto_total = models.FloatField()
    monto_pagado = models.FloatField(blank=True, null=True)
    saldo_pendiente = models.FloatField()
    fecha_vencimiento = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'cuentas_por_pagar'


class DetalleCompras(models.Model):
    compra = models.ForeignKey(Compras, models.DO_NOTHING)
    producto = models.ForeignKey('Productos', models.DO_NOTHING)
    cantidad = models.FloatField()
    precio_unitario = models.FloatField()
    subtotal = models.FloatField()

    class Meta:
        managed = False
        db_table = 'detalle_compras'


class DetalleCotizaciones(models.Model):
    cotizacion_id = models.IntegerField(blank=True, null=True)
    producto_id = models.IntegerField(blank=True, null=True)
    cantidad = models.FloatField(blank=True, null=True)
    precio_unitario = models.FloatField(blank=True, null=True)
    subtotal = models.FloatField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'detalle_cotizaciones'


class DetalleVentas(models.Model):
    venta = models.ForeignKey('Ventas', models.DO_NOTHING)
    producto = models.ForeignKey('Productos', models.DO_NOTHING)
    cantidad = models.FloatField()
    precio_unitario = models.FloatField()
    subtotal = models.FloatField()
    ganancia = models.FloatField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'detalle_ventas'


class Gastos(models.Model):
    fecha = models.TextField(blank=True, null=True)  # This field type is a guess.
    categoria = models.TextField(blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    monto = models.FloatField(blank=True, null=True)
    usuario_id = models.IntegerField(blank=True, null=True)
    comprobante = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'gastos'


class NcfSecuencia(models.Model):
    tipo = models.TextField(blank=True, null=True)
    codigo = models.TextField(blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    numero_inicial = models.IntegerField(blank=True, null=True)
    numero_final = models.IntegerField(blank=True, null=True)
    numero_actual = models.IntegerField(blank=True, null=True)
    fecha_carga = models.TextField(blank=True, null=True)  # This field type is a guess.
    activo = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'ncf_secuencia'


class PagosProveedores(models.Model):
    cuenta = models.ForeignKey(CuentasPorPagar, models.DO_NOTHING)
    monto = models.FloatField()
    fecha_pago = models.TextField(blank=True, null=True)  # This field type is a guess.
    metodo_pago = models.TextField(blank=True, null=True)
    referencia = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'pagos_proveedores'


class Productos(models.Model):
    nombre = models.TextField()
    precio = models.FloatField()
    stock = models.IntegerField()
    codigo_barras = models.TextField(unique=True, blank=True, null=True)
    stock_minimo = models.IntegerField(blank=True, null=True, default=0)
    precio_costo = models.FloatField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'productos'


class Proveedores(models.Model):
    nombre = models.TextField()
    contacto = models.TextField(blank=True, null=True)
    telefono = models.TextField(blank=True, null=True)
    email = models.TextField(blank=True, null=True)
    direccion = models.TextField(blank=True, null=True)
    ruc = models.TextField(blank=True, null=True)
    activo = models.IntegerField(blank=True, null=True)
    fecha_registro = models.TextField(blank=True, null=True)  # This field type is a guess.

    class Meta:
        managed = False
        db_table = 'proveedores'


class Usuarios(models.Model):
    nombre_usuario = models.TextField(unique=True)
    contrasena = models.TextField()
    nombre_completo = models.TextField()
    rol = models.TextField(blank=True, null=True)
    activo = models.IntegerField(blank=True, null=True)
    fecha_creacion = models.TextField(blank=True, null=True)  # This field type is a guess.

    class Meta:
        managed = False
        db_table = 'usuarios'


class Ventas(models.Model):
    folio = models.TextField(blank=True, null=True)
    cliente_id = models.IntegerField(blank=True, null=True)
    subtotal = models.FloatField(blank=True, null=True)
    itbis = models.FloatField(blank=True, null=True)
    total = models.FloatField(blank=True, null=True)
    tipo_venta = models.TextField(blank=True, null=True)
    forma_pago = models.TextField(blank=True, null=True)
    pagado = models.FloatField(blank=True, null=True)
    saldo = models.FloatField(blank=True, null=True)
    fecha = models.TextField(blank=True, null=True)  # This field type is a guess.
    usuario_id = models.IntegerField(blank=True, null=True)
    ncf = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'ventas'