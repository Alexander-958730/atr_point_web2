from django.shortcuts import render, get_object_or_404, redirect
from .models import Productos, Ventas, DetalleVentas, Clientes, Cotizaciones, DetalleCotizaciones, NcfSecuencia, Gastos, Usuarios
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.db.models import Sum, Count, F
from datetime import datetime, timedelta
from django.views.decorators.csrf import csrf_exempt
from openpyxl import Workbook
import json

# ==================== PUNTO DE VENTA ====================
def punto_venta(request):
    return render(request, 'pos/venta.html')

# ==================== BÚSQUEDA DE PRODUCTOS ====================
def buscar_producto(request):
    query = request.GET.get('codigo', '')
    
    if query == 'todos':
        productos = Productos.objects.all()
        data = [{
            'id': p.id,
            'nombre': p.nombre,
            'precio': p.precio,
            'stock': p.stock
        } for p in productos]
        return JsonResponse({'multiples': True, 'resultados': data})
    
    if not query:
        return JsonResponse({'error': 'Ingrese código, ID o nombre'}, status=400)
    
    try:
        producto = Productos.objects.get(codigo_barras=query)
        data = {
            'id': producto.id,
            'nombre': producto.nombre,
            'precio': producto.precio,
            'stock': producto.stock
        }
        return JsonResponse(data)
    except Productos.DoesNotExist:
        try:
            if query.isdigit():
                producto = Productos.objects.get(id=int(query))
                data = {
                    'id': producto.id,
                    'nombre': producto.nombre,
                    'precio': producto.precio,
                    'stock': producto.stock
                }
                return JsonResponse(data)
            else:
                raise Productos.DoesNotExist
        except Productos.DoesNotExist:
            productos = Productos.objects.filter(nombre__icontains=query)
            if productos.exists():
                data = [{
                    'id': p.id,
                    'nombre': p.nombre,
                    'precio': p.precio,
                    'stock': p.stock
                } for p in productos[:10]]
                return JsonResponse({'multiples': True, 'resultados': data})
            else:
                return JsonResponse({'error': 'Producto no encontrado'}, status=404)

# ==================== REGISTRAR VENTA ====================
def registrar_venta(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            productos = data.get('productos', [])
            total = data.get('total', 0)
            
            venta = Ventas.objects.create(
                folio=f"VENTA-{timezone.now().strftime('%Y%m%d%H%M%S')}",
                subtotal=total,
                itbis=total * 0.18,
                total=total * 1.18,
                fecha=timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                usuario_id=1
            )
            
            for item in productos:
                DetalleVentas.objects.create(
                    venta=venta,
                    producto_id=item['id'],
                    cantidad=item['cantidad'],
                    precio_unitario=item['precio'],
                    subtotal=item['precio'] * item['cantidad']
                )
            
            return JsonResponse({'success': True, 'venta_id': venta.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== DASHBOARD ====================
def dashboard(request):
    hoy = datetime.now().date()
    
    fecha_str = hoy.strftime('%Y-%m-%d')
    ventas_hoy_list = Ventas.objects.filter(fecha__contains=fecha_str)
    ventas_hoy_total = sum(v.total for v in ventas_hoy_list if v.total)
    num_ventas_hoy = ventas_hoy_list.count()
    
    stock_bajo = Productos.objects.filter(stock__lte=10)
    total_productos = Productos.objects.count()
    total_clientes = Clientes.objects.count()
    
    ncf_alertas = []
    try:
        ncf_rangos = NcfSecuencia.objects.filter(activo=1)
        for rango in ncf_rangos:
            if rango.numero_final and rango.numero_actual:
                try:
                    restantes = int(rango.numero_final) - int(rango.numero_actual) + 1
                    if restantes < 100:
                        ncf_alertas.append({
                            'tipo': rango.tipo,
                            'codigo': rango.codigo,
                            'restantes': restantes,
                            'limite': rango.numero_final
                        })
                except:
                    pass
    except:
        pass
    
    fechas = []
    montos = []
    for i in range(6, -1, -1):
        fecha = hoy - timedelta(days=i)
        fecha_str = fecha.strftime('%Y-%m-%d')
        fechas.append(fecha.strftime('%d/%m'))
        ventas_dia = Ventas.objects.filter(fecha__contains=fecha_str)
        total = sum(v.total for v in ventas_dia if v.total)
        montos.append(float(total))
    
    context = {
        'ventas_hoy': ventas_hoy_total,
        'num_ventas_hoy': num_ventas_hoy,
        'stock_bajo': stock_bajo,
        'total_productos': total_productos,
        'total_clientes': total_clientes,
        'fechas': fechas,
        'montos': montos,
        'ncf_alertas': ncf_alertas,
    }
    return render(request, 'pos/dashboard.html', context)

# ==================== PRODUCTOS ====================
def productos_lista(request):
    productos = Productos.objects.all().order_by('nombre')
    return render(request, 'pos/productos.html', {'productos': productos})

@csrf_exempt
def producto_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            producto = Productos.objects.create(
                nombre=data['nombre'],
                precio=data['precio'],
                stock=data['stock'],
                codigo_barras=data.get('codigo_barras', '')
            )
            return JsonResponse({'success': True, 'id': producto.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def producto_editar(request, id):
    if request.method == 'POST':
        try:
            producto = get_object_or_404(Productos, id=id)
            data = json.loads(request.body)
            producto.nombre = data['nombre']
            producto.precio = data['precio']
            producto.stock = data['stock']
            producto.codigo_barras = data.get('codigo_barras', '')
            producto.save()
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def producto_eliminar(request, id):
    if request.method == 'POST':
        producto = get_object_or_404(Productos, id=id)
        producto.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== CLIENTES ====================
def clientes_lista(request):
    clientes = Clientes.objects.all().order_by('nombre')
    return render(request, 'pos/clientes.html', {'clientes': clientes})

@csrf_exempt
def cliente_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            cliente = Clientes.objects.create(
                nombre=data['nombre'],
                telefono=data.get('telefono', ''),
                email=data.get('email', ''),
                direccion=data.get('direccion', '')
            )
            return JsonResponse({'success': True, 'id': cliente.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def cliente_editar(request, id):
    if request.method == 'POST':
        try:
            cliente = get_object_or_404(Clientes, id=id)
            data = json.loads(request.body)
            cliente.nombre = data['nombre']
            cliente.telefono = data.get('telefono', '')
            cliente.email = data.get('email', '')
            cliente.direccion = data.get('direccion', '')
            cliente.save()
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def cliente_eliminar(request, id):
    if request.method == 'POST':
        cliente = get_object_or_404(Clientes, id=id)
        cliente.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== COTIZACIONES ====================
def cotizaciones_lista(request):
    cotizaciones = Cotizaciones.objects.all().order_by('-id')
    productos = Productos.objects.all()
    clientes = Clientes.objects.all()
    return render(request, 'pos/cotizaciones.html', {
        'cotizaciones': cotizaciones,
        'productos': productos,
        'clientes': clientes
    })

def cotizacion_detalle(request, id):
    cotizacion = get_object_or_404(Cotizaciones, id=id)
    detalles = DetalleCotizaciones.objects.filter(cotizacion_id=id)
    productos = []
    for d in detalles:
        producto = Productos.objects.get(id=d.producto_id)
        productos.append({
            'id': producto.id,
            'nombre': producto.nombre,
            'cantidad': d.cantidad,
            'precio': d.precio_unitario,
            'subtotal': d.subtotal
        })
    return render(request, 'pos/cotizacion_detalle.html', {
        'cotizacion': cotizacion,
        'productos': productos
    })

@csrf_exempt
def cotizacion_crear(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            cliente_id = data.get('cliente_id')
            productos = data.get('productos', [])
            subtotal = sum(float(p['precio']) * float(p['cantidad']) for p in productos)
            itbis = subtotal * 0.18
            total = subtotal + itbis
            
            cotizacion = Cotizaciones.objects.create(
                folio=f"COT-{timezone.now().strftime('%Y%m%d%H%M%S')}",
                cliente_id=cliente_id,
                fecha=timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                subtotal=subtotal,
                itbis=itbis,
                total=total,
                estado='activa'
            )
            
            for item in productos:
                DetalleCotizaciones.objects.create(
                    cotizacion_id=cotizacion.id,
                    producto_id=item['id'],
                    cantidad=item['cantidad'],
                    precio_unitario=item['precio'],
                    subtotal=float(item['precio']) * float(item['cantidad'])
                )
            
            return JsonResponse({'success': True, 'id': cotizacion.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def cotizacion_convertir_venta(request, id):
    if request.method == 'POST':
        try:
            cotizacion = get_object_or_404(Cotizaciones, id=id)
            detalles = DetalleCotizaciones.objects.filter(cotizacion_id=id)
            
            venta = Ventas.objects.create(
                folio=f"VENTA-{timezone.now().strftime('%Y%m%d%H%M%S')}",
                cliente_id=cotizacion.cliente_id,
                subtotal=cotizacion.subtotal,
                itbis=cotizacion.itbis,
                total=cotizacion.total,
                fecha=timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                usuario_id=1
            )
            
            for detalle in detalles:
                DetalleVentas.objects.create(
                    venta=venta,
                    producto_id=detalle.producto_id,
                    cantidad=detalle.cantidad,
                    precio_unitario=detalle.precio_unitario,
                    subtotal=detalle.subtotal
                )
            
            cotizacion.estado = 'convertida'
            cotizacion.save()
            
            return JsonResponse({'success': True, 'venta_id': venta.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def cotizacion_eliminar(request, id):
    if request.method == 'POST':
        cotizacion = get_object_or_404(Cotizaciones, id=id)
        DetalleCotizaciones.objects.filter(cotizacion_id=id).delete()
        cotizacion.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== NCF DGII ====================
def ncf_lista(request):
    ncf_rangos = NcfSecuencia.objects.all().order_by('tipo')
    
    for ncf in ncf_rangos:
        try:
            if ncf.numero_final and ncf.numero_actual:
                final = int(ncf.numero_final) if str(ncf.numero_final).isdigit() else 0
                actual = int(ncf.numero_actual) if str(ncf.numero_actual).isdigit() else 0
                ncf.restantes = final - actual + 1
            else:
                ncf.restantes = 0
        except:
            ncf.restantes = 0
    
    return render(request, 'pos/ncf.html', {'ncf_rangos': ncf_rangos})

@csrf_exempt
def ncf_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            ncf = NcfSecuencia.objects.create(
                tipo=data['tipo'],
                codigo=data.get('codigo', ''),
                descripcion=data.get('descripcion', ''),
                numero_inicial=data['numero_inicial'],
                numero_final=data['numero_final'],
                numero_actual=data['numero_inicial'],
                fecha_carga=timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                activo=1
            )
            return JsonResponse({'success': True, 'id': ncf.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def ncf_editar(request, id):
    if request.method == 'POST':
        try:
            ncf = get_object_or_404(NcfSecuencia, id=id)
            data = json.loads(request.body)
            ncf.tipo = data['tipo']
            ncf.codigo = data.get('codigo', '')
            ncf.descripcion = data.get('descripcion', '')
            ncf.numero_inicial = data['numero_inicial']
            ncf.numero_final = data['numero_final']
            ncf.save()
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def ncf_eliminar(request, id):
    if request.method == 'POST':
        ncf = get_object_or_404(NcfSecuencia, id=id)
        ncf.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== REPORTES ====================
def reportes_ventas(request):
    return render(request, 'pos/reportes.html')

def api_ventas_por_fecha(request):
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    
    if not fecha_inicio or not fecha_fin:
        return JsonResponse({'error': 'Fechas requeridas'}, status=400)
    
    ventas = Ventas.objects.filter(fecha__contains=fecha_inicio)
    ventas = ventas.filter(fecha__contains=fecha_fin)
    
    data = []
    for venta in ventas:
        data.append({
            'id': venta.id,
            'folio': venta.folio,
            'cliente': venta.cliente_id,
            'fecha': venta.fecha,
            'subtotal': venta.subtotal,
            'itbis': venta.itbis,
            'total': venta.total,
            'usuario': venta.usuario_id
        })
    
    total_ventas = sum(v['total'] for v in data)
    
    return JsonResponse({
        'ventas': data,
        'total_ventas': total_ventas,
        'cantidad_ventas': len(data)
    })

def api_cierre_caja(request):
    from datetime import datetime
    hoy = datetime.now().date()
    fecha_str = hoy.strftime('%Y-%m-%d')
    
    ventas_hoy = Ventas.objects.filter(fecha__contains=fecha_str)
    
    total_ventas = sum(v.total for v in ventas_hoy)
    cantidad_ventas = ventas_hoy.count()
    
    top_productos = DetalleVentas.objects.filter(venta__fecha__contains=fecha_str)\
        .values('producto__nombre')\
        .annotate(total_cantidad=Sum('cantidad'), total_venta=Sum('subtotal'))\
        .order_by('-total_cantidad')[:10]
    
    return JsonResponse({
        'total_ventas': total_ventas,
        'cantidad_ventas': cantidad_ventas,
        'top_productos': list(top_productos),
        'fecha': fecha_str
    })

def api_top_productos(request):
    desde = request.GET.get('desde', '')
    hasta = request.GET.get('hasta', '')
    
    filtro = {}
    if desde:
        filtro['venta__fecha__contains'] = desde
    if hasta:
        filtro['venta__fecha__contains'] = hasta
    
    productos = DetalleVentas.objects.filter(**filtro)\
        .values('producto__id', 'producto__nombre', 'producto__precio_costo')\
        .annotate(
            total_cantidad=Sum('cantidad'),
            total_venta=Sum('subtotal'),
            ganancia=Sum(F('subtotal') - F('cantidad') * F('producto__precio_costo'))
        )\
        .order_by('-total_cantidad')[:20]
    
    return JsonResponse({'productos': list(productos)})

def exportar_excel(request):
    fecha_inicio = request.GET.get('fecha_inicio', '')
    fecha_fin = request.GET.get('fecha_fin', '')
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Reporte de Ventas"
    
    headers = ['ID', 'Folio', 'Cliente ID', 'Fecha', 'Subtotal', 'ITBIS', 'Total', 'Usuario']
    ws.append(headers)
    
    ventas = Ventas.objects.all()
    if fecha_inicio and fecha_fin:
        ventas = ventas.filter(fecha__contains=fecha_inicio)
        ventas = ventas.filter(fecha__contains=fecha_fin)
    
    for venta in ventas:
        ws.append([
            venta.id, venta.folio, venta.cliente_id, venta.fecha,
            venta.subtotal, venta.itbis, venta.total, venta.usuario_id
        ])
    
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=reporte_ventas.xlsx'
    wb.save(response)
    return response

# ==================== GASTOS ====================
def gastos_lista(request):
    gastos = Gastos.objects.all().order_by('-id')
    return render(request, 'pos/gastos.html', {'gastos': gastos})

@csrf_exempt
def gasto_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            gasto = Gastos.objects.create(
                fecha=timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                categoria=data['categoria'],
                descripcion=data['descripcion'],
                monto=data['monto'],
                usuario_id=1
            )
            return JsonResponse({'success': True, 'id': gasto.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def gasto_editar(request, id):
    if request.method == 'POST':
        try:
            gasto = get_object_or_404(Gastos, id=id)
            data = json.loads(request.body)
            gasto.categoria = data['categoria']
            gasto.descripcion = data['descripcion']
            gasto.monto = data['monto']
            gasto.save()
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def gasto_eliminar(request, id):
    if request.method == 'POST':
        gasto = get_object_or_404(Gastos, id=id)
        gasto.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

def api_resumen_gastos(request):
    desde = request.GET.get('desde', '')
    hasta = request.GET.get('hasta', '')
    
    gastos = Gastos.objects.all()
    if desde:
        gastos = gastos.filter(fecha__contains=desde)
    if hasta:
        gastos = gastos.filter(fecha__contains=hasta)
    
    total_gastos = sum(g.monto for g in gastos if g.monto)
    
    categorias = {}
    for g in gastos:
        if g.categoria not in categorias:
            categorias[g.categoria] = 0
        categorias[g.categoria] += g.monto or 0
    
    return JsonResponse({
        'total_gastos': total_gastos,
        'categorias': categorias,
        'cantidad_gastos': gastos.count()
    })

# ==================== USUARIOS ====================
def usuarios_lista(request):
    usuarios = Usuarios.objects.all().order_by('id')
    return render(request, 'pos/usuarios.html', {'usuarios': usuarios})

@csrf_exempt
def usuario_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            usuario = Usuarios.objects.create(
                nombre_usuario=data['nombre_usuario'],
                contrasena=data['contrasena'],
                nombre_completo=data['nombre_completo'],
                rol=data['rol'],
                activo=1,
                fecha_creacion=timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            )
            return JsonResponse({'success': True, 'id': usuario.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def usuario_editar(request, id):
    if request.method == 'POST':
        try:
            usuario = get_object_or_404(Usuarios, id=id)
            data = json.loads(request.body)
            usuario.nombre_usuario = data['nombre_usuario']
            usuario.nombre_completo = data['nombre_completo']
            usuario.rol = data['rol']
            if data.get('contrasena'):
                usuario.contrasena = data['contrasena']
            usuario.save()
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def usuario_eliminar(request, id):
    if request.method == 'POST':
        usuario = get_object_or_404(Usuarios, id=id)
        usuario.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
def usuario_cambiar_estado(request, id):
    if request.method == 'POST':
        usuario = get_object_or_404(Usuarios, id=id)
        usuario.activo = 0 if usuario.activo else 1
        usuario.save()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})