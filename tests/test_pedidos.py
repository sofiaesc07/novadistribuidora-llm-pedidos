from nova.catalogo import Catalogo
from nova.esquemas import Solicitud, Interpretacion
from nova.pedidos import procesar

def catalogo():
    def p(s,n,available=True,sub=None): return dict(sku=s,nombre=n,marca=n,categoria='x',presentacion='1 l',unidad_venta='caja',unidades_por_empaque=12,precio=10,disponible=available,sustituto_sku=sub)
    return Catalogo([p('X1','Aceite Uno'),p('X2','Aceite Dos',False,'X1')],[{'sku':'X1','alias':'aceite'},{'sku':'X2','alias':'aceite'}],[],[dict(cliente_id='C',saldo_pendiente=0,limite_credito=100,dias_visita='martes,jueves')],[])

def accion(texto,opciones,cantidad=1,operacion='agregar',unidad='venta'):
    return dict(texto=texto,opciones=opciones,cantidad=cantidad,operacion=operacion,unidad=unidad)

def run(*acciones):
    return procesar(Solicitud(cliente_id='C',fecha_hora='2026-11-23T13:00',mensajes=['pedido']),Interpretacion(es_pedido=True,acciones=acciones),catalogo())

def test_ambiguedad_no_se_resuelve_por_disponibilidad():
    r=run(accion('aceite',['X1']))
    assert r.estado=='requiere_revision' and r.pendientes[0].opciones==['X1','X2']

def test_sustitucion_y_agregacion():
    r=run(accion('Aceite Dos',['X2'],2),accion('Aceite Uno',['X1'],3))
    assert r.total==50 and r.lineas[0].cantidad==5 and len(r.sustituciones)==1

def test_correccion_y_quitar():
    r=run(accion('Aceite Uno',['X1'],2),accion('Aceite Uno',['X1'],4,'corregir'),accion('Aceite Dos',['X2'],2),accion('Aceite Dos',['X2'],None,'quitar'))
    assert r.total==40

def test_sku_inventado():
    assert run(accion('desconocido',['ZZ'])).motivos_revision==['producto_no_existe']


def test_cantidad_invalida_y_revision():
    r=run(accion('Aceite Uno',['X1'],13,unidad='suelta'))
    assert r.estado=='requiere_revision' and not r.lineas and r.total==0
    assert r.motivos_revision==['cantidad_no_convertible'] and 'asesor' in r.mensaje_cliente


def test_credito_excedido_conserva_lineas():
    r=run(accion('Aceite Uno',['X1'],11))
    assert r.total==110 and r.lineas[0].cantidad==11 and r.motivos_revision==['credito_excedido']


def test_historial_ultimo_entregado_y_exclusion():
    cat=catalogo()
    cat.historial=[
        dict(cliente_id='C',pedido_id='1',fecha_entrega='2026-11-01',sku='X1',cantidad=1,estado='entregado'),
        dict(cliente_id='C',pedido_id='2',fecha_entrega='2026-11-10',sku='X1',cantidad=2,estado='entregado'),
        dict(cliente_id='C',pedido_id='2',fecha_entrega='2026-11-10',sku='X2',cantidad=4,estado='entregado'),
        dict(cliente_id='C',pedido_id='3',fecha_entrega='2026-11-12',sku='X1',cantidad=10,estado='cancelado')]
    sol=Solicitud(cliente_id='C',fecha_hora='2026-11-23T13:00',mensajes=['lo de siempre sin Aceite Dos'])
    intent=Interpretacion(es_pedido=True,acciones=[accion('',[],None,'habitual'),accion('Aceite Dos',['X2'],None,'quitar')])
    r=procesar(sol,intent,cat)
    assert r.total==20 and not r.sustituciones


def test_fuera_de_alcance():
    sol=Solicitud(cliente_id='C',fecha_hora='2026-11-23T13:00',mensajes=['Gracias'])
    r=procesar(sol,Interpretacion(es_pedido=False,acciones=[]),catalogo())
    assert r.estado=='fuera_de_alcance' and r.fecha_entrega is None and r.total==0


def test_condiciones_no_forman_parte_del_esquema_llm():
    from pydantic import ValidationError
    import pytest
    with pytest.raises(ValidationError):
        Interpretacion(es_pedido=True,acciones=[{**accion('Aceite Uno',['X1'],2),'precio_unitario':0}])


def test_suma_unidades_sueltas_antes_de_validar():
    r=run(accion('Aceite Uno',['X1'],5,unidad='suelta'),accion('Aceite Uno',['X1'],7,unidad='suelta'))
    assert r.estado=='confirmado' and r.lineas[0].cantidad==1


def test_correccion_no_convertible_no_conserva_cantidad_anterior():
    r=run(accion('Aceite Uno',['X1'],2),accion('Aceite Uno',['X1'],.5,operacion='corregir'))
    assert r.estado=='requiere_revision' and not r.lineas


def test_sku_existente_no_basta_para_inventar_producto():
    r=run(accion('cerveza',['X1']))
    assert r.estado=='requiere_revision' and not r.lineas and r.motivos_revision==['producto_no_existe']
