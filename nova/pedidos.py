from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from .negocio import cantidad_en_venta, calcular_linea, excede, fecha_entrega, dinero
from .esquemas import Respuesta

def procesar(sol, intent, cat):
    base = dict(cliente_id=sol.cliente_id,estado='fuera_de_alcance',lineas=[],total=0.0,fecha_entrega=None,sustituciones=[],pendientes=[],motivos_revision=[],mensaje_cliente='Gracias por escribirnos. Un asesor atenderá su consulta.')
    if not intent.es_pedido: return Respuesta(**base)
    cantidades = defaultdict(Fraction)
    fragmentos = {}
    pendientes=[]
    def pendiente(motivo,texto,opciones):
        pendientes.append(dict(motivo=motivo,texto=texto,opciones=sorted(opciones)))
    fecha=datetime.fromisoformat(sol.fecha_hora)
    for a in intent.acciones:
        if a.operacion=='habitual':
            hist=cat.ultimo(sol.cliente_id,fecha.date())
            if not hist: pendiente('producto_no_existe','pedido habitual sin historial',[])
            for r in hist: cantidades[r['sku']]+=r['cantidad']
            continue
        candidatos = cat.resolver(a.texto, a.opciones)

        candidatos = cat.verificar_ambiguedad(
            a.texto,
            candidatos,
            sol.mensajes
        )
        if len(candidatos)!=1:
            pendiente('producto_ambiguo' if candidatos else 'producto_no_existe',a.texto,candidatos)
            continue
        sku=candidatos[0]
        if a.operacion=='quitar':
            cantidades.pop(sku,None)
            fragmentos.pop(sku,None)
            pendientes[:]=[p for p in pendientes if sku not in p['opciones']]
            continue
        q=cantidad_en_venta(a.cantidad,a.unidad,cat.productos[sku])
        if q is None:
            if a.operacion=='corregir': cantidades.pop(sku,None)
            pendiente('cantidad_no_convertible',a.texto,[sku]); continue
        fragmentos[sku]=a.texto
        if a.operacion=='corregir':
            cantidades[sku]=q
            pendientes[:]=[p for p in pendientes if not(p['motivo']=='cantidad_no_convertible' and sku in p['opciones'])]
        else: cantidades[sku]+=q
    finales=defaultdict(int); sustituciones=[]
    for sku,q in cantidades.items():
        p=cat.productos[sku]
        if q.denominator!=1:
            pendiente('cantidad_no_convertible',fragmentos.get(sku,p['nombre']),[sku]); continue
        q=int(q)
        if not p['disponible']:
            s=cat.productos.get(p['sustituto_sku'])
            if not s or not s['disponible']:
                pendiente('agotado_sin_sustituto',p['nombre'],[sku]); continue
            sustituciones.append(dict(sku_solicitado=sku,sku_entregado=s['sku'],cantidad=q)); sku=s['sku']
        finales[sku]+=q
    lineas=[calcular_linea(cat.productos[s],q,cat.escalas) for s,q in finales.items()]
    total=sum((dinero(l['subtotal']) for l in lineas),Decimal(0))
    cliente=cat.clientes[sol.cliente_id]
    motivos=list(dict.fromkeys(p['motivo'] for p in pendientes))
    if excede(cliente,total): motivos.append('credito_excedido')
    if not lineas and not motivos:
        return Respuesta(**base)
    entrega=fecha_entrega(fecha,cliente['dias_visita'])
    estado='requiere_revision' if motivos else 'confirmado'
    def describir(l):
        p=cat.productos[l['sku']]; unidad=p['unidad_venta']
        if l['cantidad']!=1: unidad += 'es' if unidad.endswith('l') else 's'
        return f"{l['cantidad']} {unidad} de {p['nombre']}"
    resumen=', '.join(describir(l) for l in lineas)
    mensaje='¡Gracias por su pedido!'
    if resumen: mensaje+=f' Productos propuestos: {resumen}. Total Q{total:.2f}.'
    if sustituciones: mensaje+=' Sustituciones: '+ '; '.join(f"{cat.productos[s['sku_solicitado']]['nombre']} por {cat.productos[s['sku_entregado']]['nombre']}" for s in sustituciones)+'.'
    mensaje+=f' Entrega {"estimada" if motivos else "programada"}: {entrega}.'
    if motivos:
        if pendientes: mensaje+=' Quedan productos o cantidades por aclarar.'
        if 'credito_excedido' in motivos: mensaje+=' Es necesario revisar el crédito disponible.'
        mensaje+=' Un asesor revisará y confirmará su pedido antes de enviarlo.'
    return Respuesta(cliente_id=sol.cliente_id,estado=estado,lineas=lineas,total=float(total),fecha_entrega=entrega,sustituciones=sustituciones,pendientes=pendientes,motivos_revision=motivos,mensaje_cliente=mensaje)
