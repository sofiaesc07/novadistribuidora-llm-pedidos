import argparse, csv, json, os, time, statistics, math, hashlib
from pathlib import Path
from dotenv import load_dotenv
import httpx, mlflow
from nova.catalogo import Catalogo
from nova.esquemas import Solicitud
from nova.interprete import Interprete, PROMPT
from nova.pedidos import procesar
from nova.observabilidad import registrar
from .scorers import puntuar

def read(path): return [json.loads(x) for x in Path(path).read_text(encoding='utf-8').splitlines() if x.strip()]
def p95(xs): return sorted(xs)[max(0,math.ceil(.95*len(xs))-1)]

def main():
    load_dotenv(); parser=argparse.ArgumentParser(); parser.add_argument('--limit',type=int); parser.add_argument('--commit',required=True); args=parser.parse_args()
    cat=Catalogo.load(os.getenv('DATA_DIR','datos'))
    cases=read('ejemplos/mensajes_dev.jsonl')+read('evaluacion/casos_propios.jsonl')
    if args.limit: cases=cases[:args.limit]
    models=[os.environ['OPENROUTER_MODEL'],os.environ['OPENROUTER_MODEL_ALT']]
    if len(set(models))!=2: raise ValueError('Configure dos modelos distintos')
    pricing={r['id']:r['pricing'] for r in httpx.get('https://openrouter.ai/api/v1/models',timeout=20).raise_for_status().json()['data']}
    mlflow.set_tracking_uri(os.environ['MLFLOW_TRACKING_URI']); exp=mlflow.set_experiment('novadistribuidora-evaluacion')
    out=Path('evidencia'); out.mkdir(exist_ok=True); summary=[]
    for model in models:
        llm=Interprete(model); rows=[]; rates=pricing[model]
        with mlflow.start_run(run_name=model,experiment_id=exp.experiment_id) as run:
            mlflow.log_params({'modelo':model,'git_commit':args.commit,'huella_datos':cat.huella,'huella_prompt':hashlib.sha256(PROMPT.encode()).hexdigest(),'temperatura':0,'n_casos':len(cases),'huella_casos':hashlib.sha256(json.dumps(cases,sort_keys=True).encode()).hexdigest(),'precio_token_entrada':rates['prompt'],'precio_token_salida':rates['completion']})
            for case in cases:
                sol=Solicitud(**case['entrada']); start=time.time_ns(); mid=start; intent=None; result=None; stats={}; error=None
                try:
                    intent,stats=llm(sol,cat); mid=time.time_ns(); result=procesar(sol,intent,cat); scores=puntuar(result.model_dump(),case['esperado'])
                except Exception as exc:
                    error=type(exc).__name__; stats=getattr(exc,'stats',stats); scores={k:0 for k in ('estado','fecha_entrega','total','lineas','pendientes','sustituciones','motivos_revision','exactitud')}
                end=time.time_ns(); ti=stats.get('input_tokens'); to=stats.get('output_tokens'); actual=stats.get('cost_usd'); cost=float(actual) if actual is not None else (ti*float(rates['prompt'])+to*float(rates['completion']) if ti is not None and to is not None else None)
                registrar(sol,intent,result,stats,start,mid if intent else end,end,sync=True)
                rows.append(dict(id=case['id'],tipo=case['tipo'],origen='propio' if case['id'].startswith('P') else 'docente',modelo=model,**scores,estado_real=result.estado if result else None,estado_esperado=case['esperado']['estado'],confirmacion_insegura=int(bool(result and result.estado=='confirmado' and case['esperado']['estado']!='confirmado')),latencia_ms=(end-start)/1e6,input_tokens=ti,output_tokens=to,costo_usd=cost,costo_tipo='reportado' if actual is not None else 'estimado' if cost is not None else 'no_disponible',error=error))
            name=model.replace('/','_'); path=out/f'{name}.csv'
            with path.open('w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
            metrics={k:statistics.mean(r[k] for r in rows) for k in scores}; costs=[r['costo_usd'] for r in rows if r['costo_usd'] is not None]
            metrics.update(confirmacion_insegura=statistics.mean(r['confirmacion_insegura'] for r in rows),latencia_media_ms=statistics.mean(r['latencia_ms'] for r in rows),latencia_p95_ms=p95([r['latencia_ms'] for r in rows]),cobertura_costo=len(costs)/len(rows),tasa_error=sum(r['error'] is not None for r in rows)/len(rows))
            if costs: metrics.update(costo_medio_usd=statistics.mean(costs),costo_total_observado_usd=sum(costs))
            for grupo in ('propio','docente'):
                subset=[r for r in rows if r['origen']==grupo]
                if subset: metrics[f'exactitud_{grupo}']=statistics.mean(r['exactitud'] for r in subset)
            metrics['cobertura_costo_reportado']=sum(r['costo_tipo']=='reportado' for r in rows)/len(rows)
            mlflow.log_metrics(metrics); mlflow.log_artifact(str(path)); summary.append({'modelo':model,'run_id':run.info.run_id,**metrics})
    if hasattr(mlflow,'flush_trace_async_logging'): mlflow.flush_trace_async_logging()
    (out/'comparacion.json').write_text(json.dumps(summary,indent=2),encoding='utf-8'); print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
