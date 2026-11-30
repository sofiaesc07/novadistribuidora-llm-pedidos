"""Comprobación determinista de etiquetas: no invoca LLM ni mide comprensión."""
import json, os
from datetime import datetime
from pathlib import Path
from decimal import Decimal
from dotenv import load_dotenv
from nova.catalogo import Catalogo
from nova.negocio import calcular_linea, fecha_entrega, excede, dinero


def verificar(cat, paths):
    resumen={}; errores=[]
    for path in paths:
        casos=[json.loads(s) for s in Path(path).read_text(encoding='utf-8').splitlines() if s.strip()]
        for caso in casos:
            e=caso['esperado']; s=caso['entrada']; id=caso['id']; cli=cat.clientes[s['cliente_id']]
            def check(ok,campo):
                if not ok: errores.append({'id':id,'campo':campo})
            fuera=e['estado']=='fuera_de_alcance'
            check(e['fecha_entrega']==(None if fuera else fecha_entrega(datetime.fromisoformat(s['fecha_hora']),cli['dias_visita'])),'fecha_entrega')
            check(e['total']==float(sum((dinero(x['subtotal']) for x in e['lineas']),Decimal(0))),'total')
            check(('credito_excedido' in e['motivos_revision'])==(False if fuera else excede(cli,e['total'])),'credito')
            for l in e['lineas']:
                p=cat.productos[l['sku']]
                check(p['disponible'] and l['cantidad']>0 and calcular_linea(p,l['cantidad'],cat.escalas)==l,'linea')
            for sub in e['sustituciones']:
                orig=cat.productos[sub['sku_solicitado']]; target=cat.productos[sub['sku_entregado']]
                check(not orig['disponible'] and orig['sustituto_sku']==target['sku'] and target['disponible'],'sustitucion')
        resumen[Path(path).name]=len(casos)
    return {'casos':resumen,'errores':errores,'huella_datos':cat.huella,'alcance':'coherencia determinista de etiquetas, no comprensión del LLM'}

def main():
    load_dotenv(); cat=Catalogo.load(os.getenv('DATA_DIR','datos'))
    resultado=verificar(cat,['ejemplos/mensajes_dev.jsonl','evaluacion/casos_propios.jsonl'])
    out=Path('evidencia'); out.mkdir(exist_ok=True)
    (out/'verificacion_reglas.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(resultado,ensure_ascii=False,indent=2))
    if resultado['errores']: raise SystemExit(1)
if __name__=='__main__': main()
