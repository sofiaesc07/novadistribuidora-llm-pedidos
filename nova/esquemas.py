from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from datetime import datetime
import re

class Solicitud(BaseModel):
    model_config = ConfigDict(extra='forbid')
    cliente_id: str = Field(min_length=1)
    fecha_hora: str
    mensajes: list[str] = Field(min_length=1)
    @field_validator('fecha_hora')
    @classmethod
    def validar_fecha(cls,v):
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}',v): raise ValueError('Use AAAA-MM-DDTHH:MM, hora de Guatemala')
        datetime.fromisoformat(v)
        return v
    @field_validator('mensajes')
    @classmethod
    def validar_mensajes(cls,v):
        if any(not x.strip() for x in v): raise ValueError('No se permiten mensajes vacíos')
        return v

class Accion(BaseModel):
    model_config = ConfigDict(extra='forbid')
    operacion: Literal['agregar','corregir','quitar','habitual']
    texto: str = Field(description='Nombre del producto como aparece en el mensaje, sin cantidad ni unidad; vacío para habitual')
    opciones: list[str] = Field(description='SKU candidatos del catálogo; vacío si no existe o habitual')
    cantidad: float | None = Field(description='Cantidad expresada, null si omitida')
    unidad: Literal['venta','suelta','docena','desconocida']

class Interpretacion(BaseModel):
    model_config = ConfigDict(extra='forbid')
    es_pedido: bool
    acciones: list[Accion]

Motivo = Literal['producto_ambiguo','producto_no_existe','agotado_sin_sustituto','cantidad_no_convertible','credito_excedido']
class Linea(BaseModel):
    sku: str
    cantidad: int = Field(gt=0)
    precio_unitario: float
    descuento_pct: int
    subtotal: float
class Pendiente(BaseModel):
    motivo: Motivo
    texto: str
    opciones: list[str]
class Sustitucion(BaseModel):
    sku_solicitado: str
    sku_entregado: str
    cantidad: int = Field(gt=0)
class Respuesta(BaseModel):
    cliente_id: str
    estado: Literal['confirmado','requiere_revision','fuera_de_alcance']
    lineas: list[Linea]
    total: float
    fecha_entrega: str | None
    sustituciones: list[Sustitucion]
    pendientes: list[Pendiente]
    motivos_revision: list[Motivo]
    mensaje_cliente: str
