from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta
from fractions import Fraction
from .catalogo import norm

def dinero(x): return Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

def cantidad_en_venta(cantidad, unidad, producto):
    """Equivalencia exacta; no redondear ni perder fracciones antes de agregar."""
    q = Decimal(str(cantidad if cantidad is not None else 1))
    if not q.is_finite() or q <= 0 or unidad not in ('venta','suelta','docena'): return None
    q = Fraction(q)
    if unidad == 'docena': q *= 12
    if unidad in ('suelta','docena'): q /= producto['unidades_por_empaque']
    return q

def convertir(cantidad, unidad, producto):
    q=cantidad_en_venta(cantidad,unidad,producto)
    return int(q) if q is not None and q.denominator==1 else None

def fecha_entrega(fecha, dias):
    dias_semana = ['lunes','martes','miercoles','jueves','viernes','sabado','domingo']
    visitas = set(norm(dias).split())
    d = fecha.date() + timedelta(days=1 + (fecha.hour >= 14))
    for _ in range(7):
        if dias_semana[d.weekday()] in visitas: return d.isoformat()
        d += timedelta(days=1)
    raise ValueError('Cliente sin días de visita válidos')

def calcular_linea(p, cantidad, escalas):
    descuento = max([0]+[e['descuento_pct'] for e in escalas if e['categoria']==p['categoria'] and cantidad>=e['cantidad_minima']])
    precio = dinero(p['precio'])
    subtotal = dinero(cantidad*precio*(1-Decimal(str(descuento))/100))
    return dict(sku=p['sku'],cantidad=cantidad,precio_unitario=float(precio),descuento_pct=int(descuento),subtotal=float(subtotal))

def excede(cliente,total):
    return dinero(cliente['saldo_pendiente'])+dinero(total)>dinero(cliente['limite_credito'])
