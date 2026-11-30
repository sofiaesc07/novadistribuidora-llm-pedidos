import argparse
import csv
import json
import os
import time
import statistics
import math
import hashlib
from pathlib import Path
from collections import Counter

from dotenv import load_dotenv
import httpx
import mlflow

from nova.catalogo import Catalogo
from nova.esquemas import Solicitud
from nova.interprete import Interprete, PROMPT
from nova.pedidos import procesar
from nova.observabilidad import registrar
from .scorers import puntuar


CAMPOS_SCORE = (
    'estado',
    'fecha_entrega',
    'total',
    'lineas',
    'pendientes',
    'sustituciones',
    'motivos_revision',
    'exactitud'
)


def read(path):
    return [
        json.loads(x)
        for x in Path(path).read_text(
            encoding='utf-8'
        ).splitlines()
        if x.strip()
    ]


def p95(xs):
    return sorted(xs)[
        max(0, math.ceil(.95 * len(xs)) - 1)
    ]


def guardar_csv(path, rows):
    if not rows:
        return

    temporal = path.with_suffix('.tmp')

    with temporal.open(
        'w', newline='', encoding='utf-8'
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=rows[0].keys()
        )

        writer.writeheader()
        writer.writerows(rows)

    temporal.replace(path)


def calcular_metricas(rows):
    metrics = {
        k: statistics.mean(r[k] for r in rows)
        for k in CAMPOS_SCORE
    }

    costos = [
        r['costo_usd']
        for r in rows
        if r['costo_usd'] is not None
    ]

    latencias = [
        r['latencia_ms'] for r in rows
    ]

    tokens_entrada = [
        r['input_tokens']
        for r in rows
        if r['input_tokens'] is not None
    ]

    tokens_salida = [
        r['output_tokens']
        for r in rows
        if r['output_tokens'] is not None
    ]

    metrics.update({
        'n_casos': len(rows),
        'casos_correctos': sum(
            r['exactitud'] for r in rows
        ),
        'casos_incorrectos': sum(
            1 - r['exactitud'] for r in rows
        ),
        'confirmacion_insegura': statistics.mean(
            r['confirmacion_insegura']
            for r in rows
        ),
        'n_confirmaciones_inseguras': sum(
            r['confirmacion_insegura']
            for r in rows
        ),
        'latencia_media_ms': statistics.mean(latencias),
        'latencia_mediana_ms': statistics.median(latencias),
        'latencia_p95_ms': p95(latencias),
        'latencia_maxima_ms': max(latencias),
        'cobertura_costo': len(costos) / len(rows),
        'cobertura_costo_reportado': sum(
            r['costo_tipo'] == 'reportado'
            for r in rows
        ) / len(rows),
        'tasa_error': sum(
            r['error'] is not None
            for r in rows
        ) / len(rows),
        'tasa_json_alternativo': sum(
            r['estrategia'] == 'json_fallback'
            for r in rows
        ) / len(rows),
        'tasa_json_recuperado': sum(
            r['estrategia'] == 'json_recuperado'
            for r in rows
        ) / len(rows)
    })

    if costos:
        metrics.update({
            'costo_medio_usd': statistics.mean(costos),
            'costo_total_observado_usd': sum(costos)
        })

    if tokens_entrada:
        metrics['tokens_entrada_medio'] = (
            statistics.mean(tokens_entrada)
        )

    if tokens_salida:
        metrics['tokens_salida_medio'] = (
            statistics.mean(tokens_salida)
        )

    for grupo in ('propio', 'docente'):
        subset = [
            r for r in rows
            if r['origen'] == grupo
        ]

        if subset:
            metrics[f'exactitud_{grupo}'] = (
                statistics.mean(
                    r['exactitud'] for r in subset
                )
            )

    return metrics


def metricas_por_tipo(rows):
    tipos = sorted({
        r['tipo'] for r in rows
    })

    resultado = []

    for tipo in tipos:
        grupo = [
            r for r in rows
            if r['tipo'] == tipo
        ]

        resultado.append({
            'tipo': tipo,
            'n_casos': len(grupo),
            'exactitud': statistics.mean(
                r['exactitud'] for r in grupo
            ),
            'casos_correctos': sum(
                r['exactitud'] for r in grupo
            ),
            'confirmaciones_inseguras': sum(
                r['confirmacion_insegura']
                for r in grupo
            ),
            'latencia_media_ms': statistics.mean(
                r['latencia_ms'] for r in grupo
            )
        })

    return resultado


def main():
    load_dotenv()

    parser = argparse.ArgumentParser()

    parser.add_argument('--limit', type=int)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--ids', nargs='+')

    args = parser.parse_args()

    if args.limit is not None and args.limit <= 0:
        parser.error('--limit debe ser mayor que cero')

    cat = Catalogo.load(
        os.getenv('DATA_DIR', 'datos')
    )

    docentes = read(
        'ejemplos/mensajes_dev.jsonl'
    )

    propios = read(
        'evaluacion/casos_propios.jsonl'
    )

    cases = [
        (c, 'docente') for c in docentes
    ] + [
        (c, 'propio') for c in propios
    ]

    if args.limit is not None:
        cases = cases[:args.limit]
    if args.ids:
        solicitados = set(args.ids)

        cases = [
            (c, origen)
            for c, origen in cases
            if c['id'] in solicitados
        ]

        encontrados = {
            c['id'] for c, _ in cases
        }

        if encontrados != solicitados:
            raise ValueError(
                f'IDs no encontrados: {solicitados - encontrados}'
            )

    if not cases:
        raise ValueError('No existen casos de evaluacion')

    modo = (
        'criticos'
        if args.ids
        else 'piloto'
        if args.limit is not None
        else 'completa'
    )

    models = [
        os.environ['OPENROUTER_MODEL'],
        os.environ['OPENROUTER_MODEL_ALT']
    ]

    if len(set(models)) != 2:
        raise ValueError(
            'Configure dos modelos distintos'
        )

    pricing = {
        r['id']: r['pricing']
        for r in httpx.get(
            'https://openrouter.ai/api/v1/models',
            timeout=20
        ).raise_for_status().json()['data']
    }

    mlflow.set_tracking_uri(
        os.environ['MLFLOW_TRACKING_URI']
    )

    exp = mlflow.set_experiment(
        'novadistribuidora-evaluacion'
    )

    out = Path('evidencia') / modo
    out.mkdir(parents=True, exist_ok=True)

    summary = []

    huella_casos = hashlib.sha256(
        json.dumps(
            cases,
            sort_keys=True
        ).encode()
    ).hexdigest()

    for model in models:

        # Evaluar cada modelo de forma independiente.
        llm = Interprete(model)

        rows = []
        rates = pricing[model]

        name = model.replace('/', '_')
        path = out / f'{name}.csv'

        with mlflow.start_run(
            run_name=f'{modo}-{model}',
            experiment_id=exp.experiment_id
        ) as run:

            mlflow.log_params({
                'modelo': model,
                'modo': modo,
                'git_commit': args.commit,
                'huella_datos': cat.huella,
                'huella_prompt': hashlib.sha256(
                    PROMPT.encode()
                ).hexdigest(),
                'temperatura': 0,
                'n_casos': len(cases),
                'huella_casos': huella_casos,
                'precio_token_entrada': rates['prompt'],
                'precio_token_salida': rates['completion'],
                'fallback_entre_modelos': False
            })

            for index, (case, origen) in enumerate(
                cases, start=1
            ):
                sol = Solicitud(**case['entrada'])

                start = time.time_ns()
                mid = start

                intent = None
                result = None
                stats = {}
                error = None

                try:
                    intent, stats = llm(sol, cat)
                    mid = time.time_ns()

                    result = procesar(
                        sol, intent, cat
                    )

                    scores = puntuar(
                        result.model_dump(),
                        case['esperado']
                    )

                except Exception as exc:
                    error = type(exc).__name__

                    stats = getattr(
                        exc, 'stats', stats
                    )

                    scores = {
                        k: 0 for k in CAMPOS_SCORE
                    }

                end = time.time_ns()

                ti = stats.get('input_tokens')
                to = stats.get('output_tokens')

                actual = stats.get('cost_usd')

                if actual is not None:
                    cost = float(actual)
                    costo_tipo = 'reportado'

                elif ti is not None and to is not None:
                    cost = (
                        ti * float(rates['prompt'])
                        + to * float(rates['completion'])
                    )

                    costo_tipo = 'estimado'

                else:
                    cost = None
                    costo_tipo = 'no_disponible'

                row = dict(
                    id=case['id'],
                    tipo=case['tipo'],
                    origen=origen,
                    modelo=model,
                    **scores,
                    estado_real=(
                        result.estado if result else None
                    ),
                    estado_esperado=(
                        case['esperado']['estado']
                    ),
                    confirmacion_insegura=int(
                        bool(
                            result
                            and result.estado == 'confirmado'
                            and case['esperado']['estado']
                            != 'confirmado'
                        )
                    ),
                    latencia_ms=(end - start) / 1e6,
                    input_tokens=ti,
                    output_tokens=to,
                    costo_usd=cost,
                    costo_tipo=costo_tipo,
                    estrategia=stats.get('estrategia'),
                    intentos=stats.get('intentos'),
                    error=error
                )

                rows.append(row)

                # Guardar resultados después de cada caso.
                guardar_csv(path, rows)

                try:
                    registrar(
                        sol,
                        intent,
                        result,
                        stats,
                        start,
                        mid if intent else end,
                        end,
                        sync=True
                    )

                except Exception as exc:
                    print(
                        'Error exportando traza:',
                        type(exc).__name__,
                        flush=True
                    )

                print(
                    f'[{index}/{len(cases)}] '
                    f'{model} | {case["id"]} | '
                    f'exacto={scores["exactitud"]} | '
                    f'error={error}',
                    flush=True
                )

            metrics = calcular_metricas(rows)

            por_tipo = metricas_por_tipo(rows)

            path_tipos = out / f'{name}_por_tipo.csv'

            guardar_csv(path_tipos, por_tipo)

            estrategias = dict(Counter(
                r['estrategia'] or 'no_disponible'
                for r in rows
            ))

            mlflow.log_metrics(metrics)

            mlflow.log_artifact(str(path))
            mlflow.log_artifact(str(path_tipos))

            summary.append({
                'modelo': model,
                'modo': modo,
                'run_id': run.info.run_id,
                'git_commit': args.commit,
                **metrics,
                'estrategias': estrategias
            })

            (out / 'comparacion.json').write_text(
                json.dumps(
                    summary,
                    indent=2,
                    ensure_ascii=False
                ),
                encoding='utf-8'
            )

    if hasattr(
        mlflow, 'flush_trace_async_logging'
    ):
        mlflow.flush_trace_async_logging()

    print(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False
        )
    )


if __name__ == '__main__':
    main()
