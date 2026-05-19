from django.shortcuts import render, get_object_or_404, redirect
from .models import Productos, Ventas, DetalleVentas, Clientes, Cotizaciones, DetalleCotizaciones, NcfSecuencia, Gastos, Usuarios
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.db.models import Sum, Count, F
from datetime import datetime, timedelta
from django.views.decorators.csrf import csrf_exempt
from openpyxl import Workbook
import json
from django.template.loader import get_template
from xhtml2pdf import pisa
from io import BytesIO
from django.core.mail import EmailMessage, send_mail
from django.conf import settings
import qrcode
import base64
from functools import wraps

# ==================== DECORADORES DE AUTENTICACIÓN ====================
def login_required(view_func):
    """Decorador para requerir inicio de sesión"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.session.get('usuario_id'):
            return redirect('/login/')
        return view_func(request, *args, **kwargs)
    return wrapper

def admin_required(view_func):
    """Decorador para requerir rol de administrador"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.session.get('usuario_id'):
            return redirect('/login/')
        if request.session.get('usuario_rol') != 'admin':
            return HttpResponse("Acceso denegado. Se requieren privilegios de administrador.", status=403)
        return view_func(request, *args, **kwargs)
    return wrapper

# ==================== AUDITORÍA ====================
def get_client_ip(request):
    """Obtiene la IP real del cliente"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def registrar_auditoria(request, accion, detalles=""):
    """Registra una acción del usuario en la auditoría"""
    try:
        from .models import Auditoria
        
        usuario_id = request.session.get('usuario_id')
        
        if usuario_id:
            auditoria = Auditoria(
                usuario_id=usuario_id,
                accion=accion,
                detalles=detalles,
                ip=get_client_ip(request)
            )
            auditoria.save()
            print(f"📝 Auditoría: {accion} - {detalles[:50]}...")
        else:
            print(f"⚠️ No se pudo registrar auditoría: usuario no autenticado")
    except Exception as e:
        print(f"❌ Error al registrar auditoría: {e}")

# ==================== GENERAR CÓDIGO QR PARA FACTURA ====================
def generar_qr_factura(venta):
    """Genera un código QR con la URL completa de ngrok"""
    # Usar la URL pública de ngrok
    dominio = "https://da6a-2001-1308-b332-fa00-1d3-5df4-ba01-508f.ngrok-free.app"
    url_verificacion = f"{dominio}/verificar/{venta.folio}"
    
    print(f"🔗 QR generado con URL: {url_verificacion}")
    
    qr = qrcode.QRCode(
        version=3,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=6,
        border=3,
    )
    qr.add_data(url_verificacion)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    img_str = base64.b64encode(buffer.getvalue()).decode()
    
    return f"data:image/png;base64,{img_str}"

# ==================== VERIFICAR FACTURA ====================
def verificar_factura(request, folio):
    """Página pública para verificar una factura por su folio"""
    from .models import Ventas, DetalleVentas, Clientes
    
    try:
        venta = Ventas.objects.get(folio=folio)
        detalles = DetalleVentas.objects.filter(venta=venta).select_related('producto')
        
        cliente = None
        if venta.cliente_id:
            try:
                cliente = Clientes.objects.get(id=venta.cliente_id)
            except Clientes.DoesNotExist:
                pass
        
        context = {
            'venta': venta,
            'detalles': detalles,
            'cliente': cliente,
            'valida': True
        }
        return render(request, 'pos/verificar_factura.html', context)
    except Ventas.DoesNotExist:
        return render(request, 'pos/verificar_factura.html', {'valida': False, 'folio': folio})

# ==================== LOGIN Y LOGOUT ====================
def login_view(request):
    """Página de inicio de sesión"""
    if request.session.get('usuario_id'):
        return redirect('/dashboard/')
    
    if request.method == 'POST':
        usuario = request.POST.get('usuario')
        contrasena = request.POST.get('contrasena')
        
        try:
            user = Usuarios.objects.get(nombre_usuario=usuario, contrasena=contrasena, activo=1)
            request.session['usuario_id'] = user.id
            request.session['usuario_nombre'] = user.nombre_usuario
            request.session['usuario_rol'] = user.rol
            request.session['usuario_completo'] = user.nombre_completo
            
            registrar_auditoria(request, 'LOGIN', f"Usuario: {usuario}, Rol: {user.rol}")
            
            return redirect('/dashboard/')
        except Usuarios.DoesNotExist:
            return render(request, 'pos/login.html', {'error': 'Usuario o contraseña incorrectos'})
    
    return render(request, 'pos/login.html')

def logout_view(request):
    """Cierre de sesión"""
    if request.session.get('usuario_id'):
        registrar_auditoria(request, 'LOGOUT', f"Usuario: {request.session.get('usuario_nombre')}")
        request.session.flush()
    return redirect('/login/')

# ==================== PUNTO DE VENTA ====================
@login_required
def punto_venta(request):
    return render(request, 'pos/venta.html')

# ==================== BÚSQUEDA DE PRODUCTOS ====================
@login_required
def buscar_producto(request):
    query = request.GET.get('codigo', '')
    
    if query == 'todos':
        productos = Productos.objects.all()
        data = [{
            'id': p.id,
            'nombre': p.nombre,
            'precio': float(p.precio),
            'stock': p.stock,
            'stock_minimo': p.stock_minimo or 0,
            'precio_costo': float(p.precio_costo) if p.precio_costo else 0
        } for p in productos]
        return JsonResponse({'multiples': True, 'resultados': data})
    
    if not query:
        return JsonResponse({'error': 'Ingrese código, ID o nombre'}, status=400)
    
    try:
        producto = Productos.objects.get(codigo_barras=query)
        data = {
            'id': producto.id,
            'nombre': producto.nombre,
            'precio': float(producto.precio),
            'stock': producto.stock,
            'stock_minimo': producto.stock_minimo or 0,
            'precio_costo': float(producto.precio_costo) if producto.precio_costo else 0
        }
        return JsonResponse(data)
    except Productos.DoesNotExist:
        try:
            if query.isdigit():
                producto = Productos.objects.get(id=int(query))
                data = {
                    'id': producto.id,
                    'nombre': producto.nombre,
                    'precio': float(producto.precio),
                    'stock': producto.stock,
                    'stock_minimo': producto.stock_minimo or 0,
                    'precio_costo': float(producto.precio_costo) if producto.precio_costo else 0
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
                    'precio': float(p.precio),
                    'stock': p.stock,
                    'stock_minimo': p.stock_minimo or 0,
                    'precio_costo': float(p.precio_costo) if p.precio_costo else 0
                } for p in productos[:10]]
                return JsonResponse({'multiples': True, 'resultados': data})
            else:
                return JsonResponse({'error': 'Producto no encontrado'}, status=404)

@csrf_exempt
# ==================== REGISTRAR VENTA ====================
@login_required
def registrar_venta(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            productos = data.get('productos', [])
            total = data.get('total', 0)
            cliente_id = data.get('cliente_id', None)
            enviar_email = data.get('enviar_email', False)
            email_cliente = data.get('email_cliente', None)
            
            # ===== VALIDAR STOCK ANTES DE REGISTRAR =====
            for item in productos:
                cantidad = int(float(item['cantidad']))
                producto = Productos.objects.get(id=item['id'])
                stock_minimo = producto.stock_minimo or 0
                stock_despues = producto.stock - cantidad
                
                if producto.stock < cantidad:
                    return JsonResponse({
                        'success': False, 
                        'error': f'❌ Stock insuficiente para "{producto.nombre}". Disponible: {producto.stock}'
                    })
                
                if stock_despues < stock_minimo:
                    return JsonResponse({
                        'success': False, 
                        'error': f'⚠️ No se puede vender "{producto.nombre}". Después de la venta quedarían {stock_despues} unidades, por debajo del stock mínimo de {stock_minimo} unidades.'
                    })
            
            usuario = Usuarios.objects.filter(activo=1).first()
            if not usuario:
                usuario = Usuarios.objects.first()
            
            # ===== GENERAR NÚMERO DE FACTURA SECUENCIAL =====
            from .models import Ventas as VentasModel
            ultima_venta = VentasModel.objects.order_by('-numero_factura').first()
            nuevo_numero = (ultima_venta.numero_factura + 1) if ultima_venta and ultima_venta.numero_factura else 1
            
            venta = Ventas.objects.create(
                folio=f"VENTA-{timezone.now().strftime('%Y%m%d%H%M%S')}",
                numero_factura=nuevo_numero,
                cliente_id=cliente_id,
                subtotal=float(total),
                itbis=float(total) * 0.18,
                total=float(total) * 1.18,
                fecha=timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                usuario_id=usuario.id if usuario else 1
            )
            
            # ===== ACTUALIZAR STOCK, CREAR DETALLES Y CALCULAR GANANCIA =====
            productos_texto = []
            for item in productos:
                cantidad = int(float(item['cantidad']))
                precio = float(item['precio'])
                subtotal = precio * cantidad
                
                # Obtener el producto para saber su precio de costo
                producto = Productos.objects.get(id=item['id'])
                precio_costo = producto.precio_costo or 0
                ganancia = (precio - precio_costo) * cantidad
                
                DetalleVentas.objects.create(
                    venta=venta,
                    producto_id=item['id'],
                    cantidad=cantidad,
                    precio_unitario=precio,
                    subtotal=subtotal,
                    ganancia=ganancia
                )
                
                # Actualizar stock
                producto.stock -= cantidad
                producto.save()
                
                stock_minimo = producto.stock_minimo or 0
                if producto.stock <= stock_minimo:
                    print(f"⚠️ ALERTA STOCK BAJO: {producto.nombre} tiene {producto.stock} unidades (mínimo: {stock_minimo})")
                
                productos_texto.append(f"   - {producto.nombre}: {cantidad} x RD${precio:.2f} = RD${subtotal:.2f}")
            
            # ===== ENVÍO DE CORREO CON PDF ADJUNTO =====
            email_enviado = False
            if enviar_email and email_cliente:
                try:
                    detalles_pdf = DetalleVentas.objects.filter(venta=venta).select_related('producto')
                    
                    cliente_pdf = None
                    if venta.cliente_id:
                        try:
                            cliente_pdf = Clientes.objects.get(id=venta.cliente_id)
                        except Clientes.DoesNotExist:
                            pass
                    
                    qr_base64 = generar_qr_factura(venta)
                    
                    empresa_pdf = {
                        'nombre': 'ATR POINT',
                        'rnc': '000000000',
                        'direccion': 'Calle Principal #123, Santo Domingo, RD',
                        'telefono': '809-000-0000',
                        'email': 'info@atrpoint.com'
                    }
                    
                    context_pdf = {
                        'venta': venta,
                        'detalles': detalles_pdf,
                        'cliente': cliente_pdf,
                        'empresa': empresa_pdf,
                        'fecha': venta.fecha,
                        'qr_base64': qr_base64,
                    }
                    
                    template = get_template('pos/factura_pdf.html')
                    html = template.render(context_pdf)
                    
                    result = BytesIO()
                    pdf = pisa.pisaDocument(BytesIO(html.encode('UTF-8')), result)
                    
                    if not pdf.err:
                        asunto = f'Factura {venta.folio} - ATR POINT'
                        mensaje = f"""
Estimado cliente,

Gracias por su compra en ATR POINT.

Adjunto encontrará su factura en formato PDF.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📄 FACTURA {venta.folio}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Total: RD${venta.total:.2f}
Fecha: {venta.fecha}

El código QR en la factura permite verificar su autenticidad.

¡Gracias por preferirnos!
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ATR POINT - Sistema de Ventas
"""
                        
                        email = EmailMessage(
                            asunto,
                            mensaje,
                            settings.DEFAULT_FROM_EMAIL or 'noreply@atrpoint.com',
                            [email_cliente]
                        )
                        
                        email.attach(f'factura_{venta.folio}.pdf', result.getvalue(), 'application/pdf')
                        email.send(fail_silently=False)
                        
                        email_enviado = True
                        print(f"✅ Email con PDF adjunto enviado a {email_cliente}")
                    else:
                        print(f"❌ Error al generar PDF: {pdf.err}")
                        
                except Exception as e:
                    print(f"❌ Error al enviar email: {e}")
            
            # ===== REGISTRAR AUDITORÍA =====
            registrar_auditoria(request, 'VENTA', f"Venta ID: {venta.id}, Folio: {venta.folio}, Total: RD${venta.total:.2f}")
            
            verificar_y_notificar_stock_bajo()
            verificar_y_notificar_ncf_bajo()
            
            return JsonResponse({
                'success': True, 
                'venta_id': venta.id,
                'email_enviado': email_enviado
            })
        except Exception as e:
            print(f"❌ Error en registrar_venta: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== DASHBOARD ====================
@login_required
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
    
    try:
        ganancia_mes = DetalleVentas.objects.filter(
            venta__fecha__month=hoy.month,
            venta__fecha__year=hoy.year
        ).aggregate(total_ganancia=Sum('ganancia'))['total_ganancia'] or 0
    except:
        ganancia_mes = 0
    
    verificar_y_notificar_stock_bajo()
    
    # Calcular total de ventas del mes
    total_ventas_mes = sum(montos)
    
    context = {
        'ventas_hoy': ventas_hoy_total,
        'num_ventas_hoy': num_ventas_hoy,
        'stock_bajo': stock_bajo,
        'total_productos': total_productos,
        'total_clientes': total_clientes,
        'fechas': fechas,
        'montos': montos,
        'ncf_alertas': ncf_alertas,
        'ganancia_mes': ganancia_mes,
        'usuario_actual': request.session.get('usuario_nombre'),
        'usuario_rol': request.session.get('usuario_rol'),
        'total_ventas_mes': total_ventas_mes,
    }
    return render(request, 'pos/dashboard.html', context)

# ==================== PRODUCTOS ====================
@login_required
def productos_lista(request):
    productos = Productos.objects.all().order_by('nombre')
    return render(request, 'pos/productos.html', {'productos': productos})

@csrf_exempt
@login_required
def producto_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            print("📦 Datos recibidos para agregar:", data)
            
            precio_costo = 0
            if 'precio_costo' in data and data['precio_costo']:
                try:
                    precio_costo = float(data['precio_costo'])
                except:
                    precio_costo = 0
            
            producto = Productos.objects.create(
                nombre=data['nombre'],
                precio=float(data['precio']),
                stock=int(data['stock']),
                codigo_barras=data.get('codigo_barras', ''),
                stock_minimo=int(data.get('stock_minimo', 5)),
                precio_costo=precio_costo
            )
            
            print(f"✅ Producto guardado: {producto.nombre} - Costo: {producto.precio_costo}, Venta: {producto.precio}")
            
            registrar_auditoria(request, 'PRODUCTO_AGREGAR', f"Producto: {data['nombre']}, Costo: {precio_costo}, Venta: {data['precio']}")
            return JsonResponse({'success': True, 'id': producto.id})
        except Exception as e:
            print(f"❌ Error en producto_agregar: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def producto_editar(request, id):
    if request.method == 'POST':
        try:
            producto = get_object_or_404(Productos, id=id)
            data = json.loads(request.body)
            print("✏️ Datos recibidos para editar:", data)
            
            precio_costo = 0
            if 'precio_costo' in data and data['precio_costo']:
                try:
                    precio_costo = float(data['precio_costo'])
                except:
                    precio_costo = 0
            
            producto.nombre = data['nombre']
            producto.precio = float(data['precio'])
            producto.stock = int(data['stock'])
            producto.codigo_barras = data.get('codigo_barras', '') or None
            producto.stock_minimo = int(data.get('stock_minimo', 5))
            producto.precio_costo = precio_costo
            producto.save()
            
            print(f"✅ Producto actualizado: {producto.nombre} - Costo: {producto.precio_costo}, Venta: {producto.precio}")
            
            registrar_auditoria(request, 'PRODUCTO_EDITAR', f"ID: {id}, Nombre: {data['nombre']}, Costo: {precio_costo}, Venta: {data['precio']}")
            return JsonResponse({'success': True})
        except Exception as e:
            print(f"❌ Error en producto_editar: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def producto_eliminar(request, id):
    if request.method == 'POST':
        producto = get_object_or_404(Productos, id=id)
        nombre = producto.nombre
        registrar_auditoria(request, 'PRODUCTO_ELIMINAR', f"ID: {id}, Nombre: {nombre}")
        producto.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== CLIENTES ====================
@login_required
def clientes_lista(request):
    clientes = Clientes.objects.all().order_by('nombre')
    return render(request, 'pos/clientes.html', {'clientes': clientes})

@csrf_exempt
@login_required
def cliente_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            print("📋 Datos recibidos para agregar cliente:", data)
            
            if not data.get('nombre'):
                return JsonResponse({'success': False, 'error': 'El nombre es obligatorio'})
            
            descuento = 0
            if 'descuento' in data and data['descuento']:
                try:
                    descuento = float(data['descuento'])
                except:
                    descuento = 0
            
            cliente = Clientes.objects.create(
                nombre=data['nombre'],
                telefono=data.get('telefono', ''),
                email=data.get('email', ''),
                direccion=data.get('direccion', ''),
                descuento=descuento
            )
            
            print(f"✅ Cliente guardado: {cliente.nombre} - Descuento: {cliente.descuento}%")
            
            registrar_auditoria(request, 'CLIENTE_AGREGAR', f"Cliente: {data['nombre']}, Descuento: {descuento}%")
            return JsonResponse({'success': True, 'id': cliente.id})
        except Exception as e:
            print(f"❌ Error en cliente_agregar: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def cliente_editar(request, id):
    if request.method == 'POST':
        try:
            cliente = get_object_or_404(Clientes, id=id)
            data = json.loads(request.body)
            print("✏️ Datos recibidos para editar cliente:", data)
            
            if not data.get('nombre'):
                return JsonResponse({'success': False, 'error': 'El nombre es obligatorio'})
            
            descuento = 0
            if 'descuento' in data and data['descuento']:
                try:
                    descuento = float(data['descuento'])
                except:
                    descuento = 0
            
            cliente.nombre = data['nombre']
            cliente.telefono = data.get('telefono', '')
            cliente.email = data.get('email', '')
            cliente.direccion = data.get('direccion', '')
            cliente.descuento = descuento
            cliente.save()
            
            print(f"✅ Cliente actualizado: {cliente.nombre} - Descuento: {cliente.descuento}%")
            
            registrar_auditoria(request, 'CLIENTE_EDITAR', f"ID: {id}, Cliente: {data['nombre']}, Descuento: {descuento}%")
            return JsonResponse({'success': True})
        except Exception as e:
            print(f"❌ Error en cliente_editar: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def cliente_eliminar(request, id):
    if request.method == 'POST':
        cliente = get_object_or_404(Clientes, id=id)
        nombre = cliente.nombre
        registrar_auditoria(request, 'CLIENTE_ELIMINAR', f"ID: {id}, Cliente: {nombre}")
        cliente.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== COTIZACIONES ====================
@login_required
def cotizaciones_lista(request):
    cotizaciones = Cotizaciones.objects.all().order_by('-id')
    productos = Productos.objects.all()
    clientes = Clientes.objects.all()
    return render(request, 'pos/cotizaciones.html', {
        'cotizaciones': cotizaciones,
        'productos': productos,
        'clientes': clientes
    })

@login_required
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
@login_required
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
            
            registrar_auditoria(request, 'COTIZACION_CREAR', f"Folio: {cotizacion.folio}, Total: RD${total:.2f}")
            return JsonResponse({'success': True, 'id': cotizacion.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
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
            
            registrar_auditoria(request, 'COTIZACION_CONVERTIR', f"Cotización ID: {id}, Venta ID: {venta.id}")
            return JsonResponse({'success': True, 'venta_id': venta.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def cotizacion_eliminar(request, id):
    if request.method == 'POST':
        cotizacion = get_object_or_404(Cotizaciones, id=id)
        folio = cotizacion.folio
        registrar_auditoria(request, 'COTIZACION_ELIMINAR', f"ID: {id}, Folio: {folio}")
        DetalleCotizaciones.objects.filter(cotizacion_id=id).delete()
        cotizacion.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== NCF DGII ====================
@login_required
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
@login_required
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
            registrar_auditoria(request, 'NCF_CARGAR', f"Tipo: {data['tipo']}, Desde: {data['numero_inicial']}, Hasta: {data['numero_final']}")
            return JsonResponse({'success': True, 'id': ncf.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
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
            registrar_auditoria(request, 'NCF_EDITAR', f"ID: {id}, Tipo: {data['tipo']}")
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def ncf_eliminar(request, id):
    if request.method == 'POST':
        ncf = get_object_or_404(NcfSecuencia, id=id)
        registrar_auditoria(request, 'NCF_ELIMINAR', f"ID: {id}, Tipo: {ncf.tipo}")
        ncf.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== REPORTES ====================
@login_required
def reportes_ventas(request):
    return render(request, 'pos/reportes.html')

@login_required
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

@login_required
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

@login_required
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

@login_required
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
@login_required
def gastos_lista(request):
    gastos = Gastos.objects.all().order_by('-id')
    return render(request, 'pos/gastos.html', {'gastos': gastos})

@csrf_exempt
@login_required
def gasto_agregar(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            gasto = Gastos.objects.create(
                fecha=timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                categoria=data['categoria'],
                descripcion=data['descripcion'],
                monto=float(data['monto']),
                usuario_id=1
            )
            registrar_auditoria(request, 'GASTO_AGREGAR', f"Categoría: {data['categoria']}, Monto: {data['monto']}")
            return JsonResponse({'success': True, 'id': gasto.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def gasto_editar(request, id):
    if request.method == 'POST':
        try:
            gasto = get_object_or_404(Gastos, id=id)
            data = json.loads(request.body)
            gasto.categoria = data['categoria']
            gasto.descripcion = data['descripcion']
            gasto.monto = float(data['monto'])
            gasto.save()
            registrar_auditoria(request, 'GASTO_EDITAR', f"ID: {id}, Categoría: {data['categoria']}, Monto: {data['monto']}")
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@login_required
def gasto_eliminar(request, id):
    if request.method == 'POST':
        gasto = get_object_or_404(Gastos, id=id)
        registrar_auditoria(request, 'GASTO_ELIMINAR', f"ID: {id}, Categoría: {gasto.categoria}, Monto: {gasto.monto}")
        gasto.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@login_required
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
@admin_required
def usuarios_lista(request):
    usuarios = Usuarios.objects.all().order_by('id')
    return render(request, 'pos/usuarios.html', {'usuarios': usuarios})

@csrf_exempt
@admin_required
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
            registrar_auditoria(request, 'USUARIO_AGREGAR', f"Usuario: {data['nombre_usuario']}, Rol: {data['rol']}")
            return JsonResponse({'success': True, 'id': usuario.id})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@admin_required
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
            registrar_auditoria(request, 'USUARIO_EDITAR', f"ID: {id}, Usuario: {data['nombre_usuario']}, Rol: {data['rol']}")
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@admin_required
def usuario_eliminar(request, id):
    if request.method == 'POST':
        usuario = get_object_or_404(Usuarios, id=id)
        nombre = usuario.nombre_usuario
        registrar_auditoria(request, 'USUARIO_ELIMINAR', f"ID: {id}, Usuario: {nombre}")
        usuario.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

@csrf_exempt
@admin_required
def usuario_cambiar_estado(request, id):
    if request.method == 'POST':
        usuario = get_object_or_404(Usuarios, id=id)
        nuevo_estado = 0 if usuario.activo else 1
        usuario.activo = nuevo_estado
        usuario.save()
        estado_texto = "activado" if nuevo_estado == 1 else "desactivado"
        registrar_auditoria(request, 'USUARIO_EDITAR', f"ID: {id}, Usuario: {usuario.nombre_usuario}, {estado_texto}")
        return JsonResponse({'success': True})
    return JsonResponse({'success': False, 'error': 'Método no permitido'})

# ==================== PÁGINA DE INICIO ====================
def inicio(request):
    if request.session.get('usuario_id'):
        return redirect('/dashboard/')
    return redirect('/login/')

# ==================== API PARA CLIENTES ====================
@login_required
def api_clientes(request):
    """Retorna la lista de clientes para el selector en JSON"""
    from .models import Clientes
    try:
        clientes = Clientes.objects.filter(activo=1).values('id', 'nombre', 'telefono', 'email', 'descuento')
        return JsonResponse({'clientes': list(clientes)})
    except:
        clientes = Clientes.objects.all().values('id', 'nombre', 'telefono', 'email', 'descuento')
        return JsonResponse({'clientes': list(clientes)})

# ==================== NOTIFICACIONES POR CORREO ====================
def verificar_y_notificar_stock_bajo(request=None):
    """Verifica productos con stock bajo y envía notificación por correo al administrador"""
    try:
        from datetime import datetime
        
        productos_criticos = []
        for p in Productos.objects.all():
            stock_minimo = p.stock_minimo or 0
            if p.stock < stock_minimo:
                productos_criticos.append({
                    'nombre': p.nombre,
                    'stock_actual': p.stock,
                    'stock_minimo': stock_minimo,
                    'faltante': stock_minimo - p.stock
                })
        
        productos_alerta = []
        for p in Productos.objects.all():
            stock_minimo = p.stock_minimo or 0
            if p.stock == stock_minimo and p.stock > 0:
                productos_alerta.append({
                    'nombre': p.nombre,
                    'stock_actual': p.stock,
                    'stock_minimo': stock_minimo
                })
        
        if not productos_criticos and not productos_alerta:
            return False
        
        mensaje = f"""
Estimado administrador,

Se han detectado productos con stock BAJO o CRÍTICO en el sistema ATR POINT.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔴 PRODUCTOS POR DEBAJO DEL MÍNIMO (URGENTE)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
        
        for p in productos_criticos:
            mensaje += f"""
📦 {p['nombre']}
   • Stock actual: {p['stock_actual']} unidades
   • Stock mínimo: {p['stock_minimo']} unidades
   • Faltante: {p['faltante']} unidades
   • Estado: 🔴 CRÍTICO - ¡REPONER URGENTE!
"""
        
        if productos_alerta:
            mensaje += f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🟡 PRODUCTOS EN EL MÍNIMO (ALERTA)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
            for p in productos_alerta:
                mensaje += f"""
📦 {p['nombre']}
   • Stock actual: {p['stock_actual']} unidades
   • Stock mínimo: {p['stock_minimo']} unidades
   • Estado: 🟡 EN EL LÍMITE - Reponer pronto
"""
        
        mensaje += f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 RESUMEN:
   • Productos críticos: {len(productos_criticos)}
   • Productos en alerta: {len(productos_alerta)}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚠️ ACCIÓN REQUERIDA: Realice un pedido de reposición lo antes posible.

---
ATR POINT - Sistema de Ventas Professional
📅 Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
"""
        
        asunto = f"⚠️ ALERTA STOCK BAJO - {len(productos_criticos)} producto(s) crítico(s)"
        
        send_mail(
            asunto,
            mensaje,
            settings.DEFAULT_FROM_EMAIL or 'noreply@atrpoint.com',
            [settings.EMAIL_HOST_USER],
            fail_silently=False,
        )
        
        print(f"✅ Notificación de stock bajo enviada a {settings.EMAIL_HOST_USER}")
        print(f"   - {len(productos_criticos)} productos críticos")
        print(f"   - {len(productos_alerta)} productos en alerta")
        return True
        
    except Exception as e:
        print(f"❌ Error en notificación de stock: {e}")
        return False

def verificar_y_notificar_ncf_bajo(request=None):
    """Verifica NCF próximos a agotarse y envía notificación"""
    try:
        from datetime import datetime
        
        ncf_bajos = []
        ncf_rangos = NcfSecuencia.objects.filter(activo=1)
        
        for rango in ncf_rangos:
            if rango.numero_final and rango.numero_actual:
                restantes = int(rango.numero_final) - int(rango.numero_actual) + 1
                if restantes <= 100:
                    ncf_bajos.append({
                        'descripcion': rango.descripcion,
                        'restantes': restantes,
                        'tipo': rango.tipo
                    })
        
        if not ncf_bajos:
            return False
        
        ncf_lista = ""
        for n in ncf_bajos:
            ncf_lista += f"• {n['descripcion']}: Solo quedan {n['restantes']} comprobantes\n"
        
        asunto = "⚠️ ALERTA: Comprobantes Fiscales por Agotarse - ATR POINT"
        mensaje = f"""
Estimado administrador,

Se están agotando los siguientes comprobantes fiscales NCF:

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📄 NCF POR AGOTARSE (≤ 100 restantes)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{ncf_lista}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⚠️ IMPORTANTE: Debe cargar nuevos rangos de NCF en el sistema
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

---
ATR POINT - Sistema de Ventas Professional
📅 Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
"""
        
        send_mail(
            asunto,
            mensaje,
            settings.DEFAULT_FROM_EMAIL or 'noreply@atrpoint.com',
            [settings.EMAIL_HOST_USER],
            fail_silently=False,
        )
        print(f"✅ Notificación de NCF bajo enviada a {settings.EMAIL_HOST_USER}")
        print(f"   - {len(ncf_bajos)} tipos de comprobantes")
        return True
        
    except Exception as e:
        print(f"❌ Error en notificación de NCF: {e}")
        return False

def notificar_alertas(request):
    """Endpoint para verificar alertas manualmente"""
    stock = verificar_y_notificar_stock_bajo()
    ncf = verificar_y_notificar_ncf_bajo()
    
    if stock or ncf:
        return JsonResponse({'success': True, 'stock_enviado': stock, 'ncf_enviado': ncf})
    return JsonResponse({'success': True, 'mensaje': 'No hay alertas activas'})

# ==================== VER AUDITORÍA (SOLO ADMIN) ====================
@admin_required
def auditoria_lista(request):
    """Muestra el registro de auditoría"""
    from .models import Auditoria
    
    auditorias = Auditoria.objects.all().select_related('usuario')
    
    acciones = Auditoria.ACCIONES
    
    accion_filter = request.GET.get('accion', '')
    fecha_desde = request.GET.get('fecha_desde', '')
    fecha_hasta = request.GET.get('fecha_hasta', '')
    
    if accion_filter:
        auditorias = auditorias.filter(accion=accion_filter)
    if fecha_desde:
        auditorias = auditorias.filter(fecha__date__gte=fecha_desde)
    if fecha_hasta:
        auditorias = auditorias.filter(fecha__date__lte=fecha_hasta)
    
    context = {
        'auditorias': auditorias,
        'acciones': acciones,
        'accion_seleccionada': accion_filter,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
    }
    return render(request, 'pos/auditoria.html', context)

# ==================== FACTURAS LISTA ====================
@login_required
def facturas_lista(request):
    """Listado de todas las facturas"""
    from .models import Ventas
    
    facturas = Ventas.objects.all().order_by('-numero_factura')
    
    # Búsqueda por número de factura
    busqueda = request.GET.get('busqueda', '')
    if busqueda:
        if busqueda.isdigit():
            facturas = facturas.filter(numero_factura=int(busqueda))
        else:
            facturas = facturas.filter(folio__icontains=busqueda)
    
    context = {
        'facturas': facturas,
        'busqueda': busqueda,
    }
    return render(request, 'pos/facturas_lista.html', context)

# ==================== DEVOLUCIÓN DE FACTURA ====================
@admin_required
def devolucion_factura(request, factura_id):
    """Procesar devolución de una factura (solo admin)"""
    from .models import Ventas, DetalleVentas
    
    venta = get_object_or_404(Ventas, id=factura_id)
    
    if request.method == 'POST':
        codigo_secreto = request.POST.get('codigo_secreto', '')
        
        # Código secreto del administrador (cámbialo por uno seguro)
        CODIGO_ADMIN = 'ADMIN2024'
        
        if codigo_secreto != CODIGO_ADMIN:
            return JsonResponse({'success': False, 'error': 'Código secreto incorrecto'})
        
        if venta.anulada:
            return JsonResponse({'success': False, 'error': 'Esta factura ya fue anulada'})
        
        try:
            # Revertir stock
            detalles = DetalleVentas.objects.filter(venta=venta)
            for detalle in detalles:
                producto = detalle.producto
                producto.stock += detalle.cantidad
                producto.save()
            
            # Marcar venta como anulada
            venta.anulada = True
            venta.save()
            
            # Registrar en auditoría
            registrar_auditoria(request, 'DEVOLUCION', f"Factura #{venta.numero_factura} anulada")
            
            return JsonResponse({'success': True, 'mensaje': 'Devolución procesada correctamente'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    
    return render(request, 'pos/devolucion.html', {'venta': venta})

# ==================== FACTURA PDF CON CÓDIGO QR ====================
@login_required
def factura_pdf(request, venta_id):
    """Genera un PDF de la factura de venta usando xhtml2pdf con código QR"""
    venta = get_object_or_404(Ventas, id=venta_id)
    detalles = DetalleVentas.objects.filter(venta=venta).select_related('producto')
    
    cliente = None
    if venta.cliente_id:
        try:
            cliente = Clientes.objects.get(id=venta.cliente_id)
        except Clientes.DoesNotExist:
            pass
    
    qr_base64 = generar_qr_factura(venta)
    
    empresa = {
        'nombre': 'ATR POINT',
        'rnc': '000000000',
        'direccion': 'Calle Principal #123, Santo Domingo, RD',
        'telefono': '809-000-0000',
        'email': 'info@atrpoint.com'
    }
    
    context = {
        'venta': venta,
        'detalles': detalles,
        'cliente': cliente,
        'empresa': empresa,
        'fecha': venta.fecha,
        'qr_base64': qr_base64,
    }
    
    template = get_template('pos/factura_pdf.html')
    html = template.render(context)
    
    result = BytesIO()
    pdf = pisa.pisaDocument(BytesIO(html.encode('UTF-8')), result)
    
    if pdf.err:
        return HttpResponse(f'Error al generar PDF: {pdf.err}', status=400)
    
    response = HttpResponse(result.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename=factura_{venta.folio}.pdf'
    return response