from fastapi.testclient import TestClient
from nova.api import create_app
from nova.esquemas import Interpretacion
from test_pedidos import catalogo, accion

def fake(sol,cat): return Interpretacion(es_pedido=True,acciones=[accion('Aceite Uno',['X1'],2)]),{}

def test_contrato():
    with TestClient(create_app(catalogo(),fake)) as c:
        s=dict(cliente_id='C',fecha_hora='2026-11-23T13:00',mensajes=['2 cajas de aceite uno'])
        assert c.post('/v1/pedidos/interpretar',json=s).json()['total']==20
        assert c.post('/v1/pedidos/interpretar',json={**s,'cliente_id':'ZZ'}).status_code==404
        for invalid in ({**s,'mensajes':[]},{**s,'fecha_hora':'2026-02-30T12:00'},{**s,'fecha_hora':'2026-11-23T12:00:00'},{**s,'mensajes':[' ']}):
            assert c.post('/v1/pedidos/interpretar',json=invalid).status_code==422


def test_mlflow_degradado_no_impide_pedido(monkeypatch):
    monkeypatch.setattr('nova.api.disponible',lambda:False)
    def error(*args): raise ConnectionError('MLflow no disponible')
    monkeypatch.setattr('nova.api.registrar',error)
    with TestClient(create_app(catalogo(),fake)) as c:
        assert c.get('/health').json()['estado']=='degradado'
        s=dict(cliente_id='C',fecha_hora='2026-11-23T13:00',mensajes=['2 cajas de aceite uno'])
        r=c.post('/v1/pedidos/interpretar',json=s)
        assert r.status_code==200 and r.json()['total']==20


def test_entrada_invalida_no_llama_llm():
    def forbidden(*args): raise AssertionError('No debe invocar el modelo')
    with TestClient(create_app(catalogo(),forbidden)) as c:
        assert c.post('/v1/pedidos/interpretar',json={'cliente_id':'C','fecha_hora':'invalida','mensajes':[]}).status_code==422
        assert c.post('/v1/pedidos/interpretar',json={'cliente_id':'NO','fecha_hora':'2026-11-23T13:00','mensajes':['hola']}).status_code==404
