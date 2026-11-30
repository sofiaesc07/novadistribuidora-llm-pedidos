from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from dotenv import load_dotenv
import os, logging, time
from .catalogo import Catalogo
from .interprete import InterpreteResiliente
from .pedidos import procesar
from .esquemas import Solicitud, Respuesta
from .observabilidad import disponible, registrar, registrar_http_error

load_dotenv()
logger=logging.getLogger(__name__)

def create_app(catalogo=None, interprete=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.cat=catalogo if catalogo is not None else Catalogo.load(os.getenv('DATA_DIR','datos'))
        app.state.interprete=interprete if interprete is not None else InterpreteResiliente()        
        yield
    app=FastAPI(title='NovaDistribuidora',version='1.0.0',lifespan=lifespan)
    def registrar_rechazo(status, ruta):
        try: registrar_http_error(status,ruta)
        except Exception: logger.warning('No se pudo registrar solicitud rechazada')

    @app.exception_handler(RequestValidationError)
    async def validacion(request: Request, exc: RequestValidationError):
        registrar_rechazo(422,request.url.path)
        return await request_validation_exception_handler(request,exc)

    @app.get('/health')
    def health():
        return {'estado':'ok'} if disponible() else {'estado':'degradado','motivo':'MLflow no disponible'}
    @app.post('/v1/pedidos/interpretar',response_model=Respuesta)
    def interpretar(sol: Solicitud):
        if sol.cliente_id not in app.state.cat.clientes:
            registrar_rechazo(404,'/v1/pedidos/interpretar')
            raise HTTPException(404,'Cliente inexistente')
        inicio=time.time_ns(); intermedio=inicio; intent=None; respuesta=None; stats={}
        try:
            intent,stats=app.state.interprete(sol,app.state.cat)
            intermedio=time.time_ns()
            respuesta=procesar(sol,intent,app.state.cat)
            return respuesta
        except Exception as exc:
            stats=getattr(exc,'stats',stats)
            logger.exception('Error interpretando pedido')
            raise HTTPException(503,'No fue posible interpretar el pedido; reintente o contacte a un asesor')
        finally:
            try: registrar(sol,intent,respuesta,stats,inicio,intermedio if intent else time.time_ns(),time.time_ns())
            except Exception: logger.warning('Observabilidad no disponible')
    return app

app=create_app()
