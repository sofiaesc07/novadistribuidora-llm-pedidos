# Decisiones técnicas | NovaDistribuidora

## 1. Interpretación y arquitectura

Una cadena con `ChatOpenRouter.with_structured_output()` en lugar de un agente ReAct con varias vueltas. En este caso los pasos son conocidos y no requieren que un LLM elija herramientas o calcule dinero. El enfoque reduce llamadas y evita darle permisos de escritura. La estructura se valida con Pydantic, siguiendo la sesión 6. Una primera implementación usó `ChatOpenAI` con la API compatible de OpenRouter; la integración final usa `ChatOpenRouter`, el componente de clase, para obtener metadatos nativos de tokens, proveedor y costo.

## 2. Contexto y correspondencia de productos

Se incluye el catálogo completo (44 SKU), los alias y únicamente el historial entregado del cliente necesario para resolver referencias. No se incluyen saldos, precios ni propietarios en el prompt. Se prefirió esto a embeddings/RAG top-k porque el catálogo es pequeño y es importante no perder presentaciones ambiguas. Python valida los SKU, coincidencias directas, familias documentadas y corroboración léxica de candidatos. El umbral léxico es conservador y puede elevar la revisión de alias nuevos; se valida en evaluación. El LLM puede equivocarse al interpretar intención o cantidad, por lo que no se afirma inmunidad absoluta a inyección de instrucciones.

## 3. Reglas deterministas

`Decimal` con `ROUND_HALF_UP` para moneda; `Fraction` para cantidades exactas. Se suman menciones del mismo SKU antes de validar que la cantidad final equivalga a empaques completos. La corrección sustituye la cantidad previa y una exclusión elimina la línea. El último pedido entregado se busca por cliente y fecha. Los sustitutos disponibles conservan cantidad; los SKU entregados se agregan antes de calcular el descuento. Se aplica el mayor porcentaje por categoría alcanzado por la línea, nunca un descuento del mensaje. El crédito usa el saldo y límite del catálogo. La fecha es la primera visita estrictamente posterior al día efectivo; a las 14:00 se suma un día. Los 84 casos publicados coinciden con las comprobaciones de calendario, crédito, líneas y totales. Esta verificación no mide comprensión del LLM.

## 4. Confirmación y revisión humana

Se prefirió una plantilla determinista a otra llamada de LLM: evita que la redacción contradiga precio, cantidad, disponibilidad o fecha. No promete entrega definitiva cuando hay revisión. Los motivos se derivan del código, no de una decisión libre del modelo. Un fallo técnico del modelo se informa como 503 sin inventar un pedido. La API propone un pedido y no ejecuta ventas, reserva inventario ni realiza cambios de crédito.

## 5. Observabilidad y evaluación

MLflow registra trazas con spans de extracción y reglas, tiempo medido, tokens y costo reportado cuando existe. Se registran también rechazos 404/422 sin guardar sus cuerpos. El servidor de observabilidad no es crítico: timeout corto, exportación aislada por cola acotada; las trazas no se recuperan durante la caída. No se usa Model Registry: los modelos son servicios externos, no artefactos entrenados localmente.

La evaluación reproducible compara los mismos 104 casos, temperatura, código y huella de datos. Hay 84 casos de desarrollo del docente y 20 casos propios etiquetados antes de llamar a los modelos. Los casos propios tienen fechas y combinaciones nuevas; no son una prueba ciega independiente de la arquitectura. El scorer usa coincidencias estructurales exactas y no exige texto idéntico del pendiente. La confirmación se revisa cualitativamente. El costo por tarifa pública es estimado si falta el costo reportado. Se reportan cobertura y tasa de error. El criterio de riesgo es confirmar cuando el pedido debía revisarse o estar fuera de alcance.

## 6. Elección del modelo (pendiente de corrida real)

Candidatos provisionales: `openai/gpt-4o-mini` y `google/gemini-2.5-flash`. Ambos se configuran por `.env`, con temperatura 0 y salida estructurada por llamadas a herramientas. Se comparará primero seguridad y exactitud, luego latencia p95 y costo. No se ha seleccionado un ganador basado en resultados de OpenRouter todavía. Completar este apartado con los run ID y métricas obtenidos antes de crear `entrega-lab3`.

## 7. Despliegue, Git y reproducibilidad

Docker Compose levanta API y MLflow; datos oficiales por montaje solo lectura y credenciales por entorno. MLflow persiste en volumen. Git versiona el código, dependencias directas, casos propios y evidencia. No se suben los Parquet ni las credenciales. Se registra SHA-256 de los cinco archivos y del conjunto de casos, hash del prompt y commit Git. La dependencia directa se fija por versión; el bloqueo completo de dependencias transitivas requiere capturar `pip freeze` tras instalar el entorno real.

Ramas funcionales y commits atómicos como en sesión 2. La integración de estas ramas dependientes se hará con merge commits para mantener la ascendencia y diffs incrementales; no se reescribe el historial publicado. CI ejecuta pruebas sin OpenRouter ni datos oficiales. Los PR se crearán realmente en GitHub, no se simulan aprobaciones.

No se incluye Airflow porque la solicitud es síncrona y no requiere un DAG programado; no se exige DVC porque el equipo docente provee los archivos y solicita excluirlos del repositorio. No se incluye MCP en la ruta crítica: la sesión 8 recomienda herramientas locales para una aplicación y MCP cuando varios clientes LLM necesitan descubrir las mismas herramientas. FastAPI cubre el contrato actual sin añadir otro proceso.

## Referencias técnicas

- Presentaciones del curso: sesiones 2 (Git), 4 (MLflow), 5 (Docker/FastAPI), 6 (LangChain), 8 (MCP) y enunciado de Lab 3.
- ChatOpenRouter: https://reference.langchain.com/python/langchain-openrouter/chat_models/ChatOpenRouter
- MLflow Tracing: https://mlflow.org/docs/latest/api_reference/python_api/mlflow.html
