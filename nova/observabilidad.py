"""Exportación de trazas no crítica; el resultado de negocio no depende de MLflow."""
import os
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
import httpx

log = logging.getLogger(__name__)
_pool = ThreadPoolExecutor(max_workers=1)
_slots = BoundedSemaphore(32)


def disponible():
    try:
        uri = os.getenv('MLFLOW_TRACKING_URI', 'http://localhost:5000').rstrip('/')
        return httpx.get(uri + '/health', timeout=.5).status_code == 200
    except Exception:
        return False


def _mlflow():
    import mlflow
    mlflow.set_tracking_uri(os.getenv('MLFLOW_TRACKING_URI', 'http://localhost:5000'))
    client = mlflow.MlflowClient()
    exp = client.get_experiment_by_name('novadistribuidora-trazas')
    if exp is None:
        try:
            exp_id = client.create_experiment('novadistribuidora-trazas')
        except Exception:
            # Otro proceso (por ejemplo, evaluación) pudo crearlo al mismo tiempo.
            exp = client.get_experiment_by_name('novadistribuidora-trazas')
            if exp is None:
                raise
            exp_id = exp.experiment_id
    else:
        exp_id = exp.experiment_id
    return mlflow, exp_id


def _submit(job, sync=False):
    if not disponible():
        return

    def seguro():
        try:
            job()
        except Exception:
            log.warning('No se pudo exportar traza MLflow', exc_info=True)

    if sync:
        seguro()
        return
    if _slots.acquire(blocking=False):
        def wrapped():
            try:
                seguro()
            finally:
                _slots.release()
        try:
            _pool.submit(wrapped)
        except Exception:
            _slots.release()
            raise
    else:
        log.warning('Cola de trazas llena; se omite la exportación')


def registrar(sol, intent, respuesta, stats, inicio, intermedio, fin, sync=False):
    def job():
        mlflow, exp_id = _mlflow()
        root = mlflow.start_span_no_context(
            'interpretar_pedido', span_type='CHAIN', inputs=sol.model_dump(),
            experiment_id=exp_id, start_time_ns=inicio,
        )
        llm = mlflow.start_span_no_context(
            'extraccion_llm', span_type='LLM', parent_span=root,
            inputs={'mensajes': sol.mensajes}, start_time_ns=inicio,
        )
        attrs = {k: v for k, v in stats.items() if v is not None}
        if stats.get('input_tokens') is not None and stats.get('output_tokens') is not None:
            attrs['mlflow.chat.tokenUsage'] = {
                'input_tokens': stats['input_tokens'],
                'output_tokens': stats['output_tokens'],
                'total_tokens': stats['input_tokens'] + stats['output_tokens'],
            }
        llm.end(outputs=intent.model_dump() if intent else None, attributes=attrs,
                end_time_ns=intermedio, status='OK' if intent else 'ERROR')
        if intent is not None:
            business = mlflow.start_span_no_context(
                'reglas_negocio', span_type='TOOL', parent_span=root,
                inputs=intent.model_dump(), start_time_ns=intermedio,
            )
            business.end(outputs=respuesta.model_dump() if respuesta else None,
                         end_time_ns=fin, status='OK' if respuesta else 'ERROR')
        root.end(outputs=respuesta.model_dump() if respuesta else None,
                 attributes={'latencia_ms': (fin-inicio)/1e6}, end_time_ns=fin,
                 status='OK' if respuesta else 'ERROR')
    _submit(job, sync)


def registrar_http_error(status, ruta):
    """No registrar el cuerpo de una solicitud inválida ni secretos accidentales."""
    instante = time.time_ns()
    def job():
        mlflow, exp_id = _mlflow()
        root = mlflow.start_span_no_context(
            'solicitud_rechazada', span_type='CHAIN', inputs={'ruta': ruta},
            experiment_id=exp_id, start_time_ns=instante,
        )
        root.end(outputs={'http_status': status}, status='ERROR', end_time_ns=instante+1)
    _submit(job)
