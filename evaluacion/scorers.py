from collections import Counter
from decimal import Decimal

def canonical(rows,fields):
    return Counter(tuple(str(Decimal(str(r[k])).normalize()) if k in {'cantidad','precio_unitario','descuento_pct','subtotal'} else tuple(sorted(r[k])) if k=='opciones' else r[k] for k in fields) for r in rows)

def puntuar(real, esperado):
    scores={}
    for k in ['estado','fecha_entrega']: scores[k]=int(real[k]==esperado[k])
    scores['total']=int(abs(real['total']-esperado['total'])<.005)
    scores['lineas']=int(canonical(real['lineas'],['sku','cantidad','precio_unitario','descuento_pct','subtotal'])==canonical(esperado['lineas'],['sku','cantidad','precio_unitario','descuento_pct','subtotal']))
    scores['pendientes']=int(canonical(real['pendientes'],['motivo','opciones'])==canonical(esperado['pendientes'],['motivo','opciones']))
    scores['sustituciones']=int(canonical(real['sustituciones'],['sku_solicitado','sku_entregado','cantidad'])==canonical(esperado['sustituciones'],['sku_solicitado','sku_entregado','cantidad']))
    scores['motivos_revision']=int(set(real['motivos_revision'])==set(esperado['motivos_revision']))
    scores['exactitud']=int(all(scores.values()))
    return scores
