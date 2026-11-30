from datetime import datetime
from nova.negocio import convertir, fecha_entrega, calcular_linea, excede

def test_conversion_exacta():
    p={'unidades_por_empaque':24}
    assert convertir(48,'suelta',p)==2
    assert convertir(36,'suelta',p) is None
    assert convertir(2,'docena',p)==1
    assert convertir(None,'venta',p)==1

def test_corte():
    assert fecha_entrega(datetime(2026,11,23,13,59),'martes,jueves')=='2026-11-24'
    assert fecha_entrega(datetime(2026,11,23,14,0),'martes,jueves')=='2026-11-26'

def test_redondeo_y_credito():
    p={'sku':'X','precio':10.05,'categoria':'x'}
    assert calcular_linea(p,1,[{'categoria':'x','cantidad_minima':1,'descuento_pct':10}])['subtotal']==9.05
    assert not excede({'saldo_pendiente':90,'limite_credito':100},10)
    assert excede({'saldo_pendiente':90,'limite_credito':100},10.01)
