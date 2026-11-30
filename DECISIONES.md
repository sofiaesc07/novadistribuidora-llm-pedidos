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

## 6. Elección del modelo

Se evaluaron dos alternativas mediante OpenRouter y LangChain: `openai/gpt-4o-mini` y `google/gemini-2.5-flash`. Ambos modelos utilizaron el mismo catálogo, prompt, temperatura, reglas de negocio y conjunto de evaluación, sin activar el fallback entre modelos durante los experimentos.

### Evaluación completa V1

Se realizaron 208 interpretaciones correspondientes a 84 casos docentes y 20 casos propios por modelo. La versión evaluada corresponde al commit `6cf39624249bdd831d4a924496dcc8e463772967`.

| Métrica | GPT-4o mini | Gemini 2.5 Flash |
|---|---:|---:|
| Casos evaluados | 104 | 104 |
| Casos correctos | 73 | 62 |
| Exactitud completa | 70.19 % | 59.62 % |
| Exactitud docente | 69.05 % | 54.76 % |
| Exactitud propia | 75.00 % | 80.00 % |
| Confirmaciones inseguras | 6 | 2 |
| Latencia promedio | 2342.43 ms | 1611.25 ms |
| Latencia p95 | 4119.40 ms | 2807.15 ms |
| Costo promedio USD | 0.00040658 | 0.00073011 |
| Costo total USD | 0.04228410 | 0.07593127 |
| Tasa de error técnico | 0 % | 0 % |

El costo total de esta evaluación fue de USD 0.11821537. La cobertura de costos reportados fue del 100 % para ambos modelos.

Run ID de MLflow:

- GPT-4o mini: `664201cff0ea46319ceafcca8fae245a`
- Gemini 2.5 Flash: `9d5629df4abc46c9a10248151bd059d6`

### Mejora del prompt y evaluación de casos críticos V2

A partir de los resultados se identificaron seis casos que presentaban riesgos de confirmación incorrecta. Se reforzaron las instrucciones relacionadas con productos inexistentes, menciones ambiguas, cantidades fraccionarias y exhaustividad de la extracción.

La versión mejorada corresponde al commit `3867075e4b518f0ed98b7b71b41f48a525c4ae67`.

| Métrica | GPT-4o mini | Gemini 2.5 Flash |
|---|---:|---:|
| Casos evaluados | 6 | 6 |
| Casos correctos | 3 | 5 |
| Exactitud | 50.00 % | 83.33 % |
| Confirmaciones inseguras antes | 6 | 2 |
| Confirmaciones inseguras después | 2 | 0 |
| Latencia promedio | 1979.56 ms | 1734.55 ms |
| Costo promedio USD | 0.00049350 | 0.00135610 |

Run ID de MLflow:

- GPT-4o mini: `d09ecf12e26f4279a2f68cf79b5caa3f`
- Gemini 2.5 Flash: `28a9acf0a3354a449ebefe3ef77efc2b`

### Evaluación completa V2

Posteriormente se realizó una segunda evaluación completa con el prompt mejorado, correspondiente al commit `3867075e4b518f0ed98b7b71b41f48a525c4ae67`. Se utilizaron nuevamente los 84 casos docentes y los 20 casos propios para cada modelo.

| Métrica | GPT-4o mini | Gemini 2.5 Flash |
|---|---:|---:|
| Casos evaluados | 104 | 104 |
| Casos correctos | 75 | 55 |
| Exactitud completa | 72.12 % | 52.88 % |
| Exactitud docente | 70.24 % | 44.05 % |
| Exactitud propia | 80.00 % | 90.00 % |
| Confirmaciones inseguras | 3 | 0 |
| Latencia promedio | 2598.26 ms | 2097.12 ms |
| Latencia p95 | 5960.89 ms | 3776.65 ms |
| Costo promedio USD | 0.00043788 | 0.00082253 |
| Costo total observado USD | 0.04553970 | 0.08472109 |
| Cobertura de costos | 100 % | 99.04 % |
| Tasa de error técnico | 0 % | 0.96 % |

El costo total observado de esta evaluación fue de USD 0.13026079.

Run ID de MLflow:

- GPT-4o mini: `329d321e58ec4887b8293d6894033215`
- Gemini 2.5 Flash: `d762a8485522480f805ab84d0b1bde3d`

Los resultados muestran que GPT-4o mini incrementó su exactitud general y redujo sus confirmaciones inseguras de seis a tres. Gemini redujo sus confirmaciones inseguras de dos a cero, aunque presentó una disminución de exactitud general y un error técnico durante la evaluación.

Se mantiene Gemini como modelo principal debido a la prioridad asignada a la seguridad comercial y la latencia. GPT-4o mini permanece como modelo alternativo por su menor costo y mayor exactitud general observada.

### Decisión final

Se seleccionó Gemini 2.5 Flash como modelo principal y GPT-4o mini como modelo alternativo.

Aunque GPT-4o mini presentó mayor exactitud general y menor costo en la evaluación completa V1, Gemini obtuvo menos confirmaciones inseguras, menor latencia y mayor exactitud en los casos propios. Además, presentó un comportamiento favorable en la reevaluación de los casos críticos después de mejorar el prompt.

Desde la perspectiva del negocio, se priorizó reducir el riesgo de confirmar pedidos que requieren revisión humana, considerando que una confirmación incorrecta puede generar problemas operativos y afectar la experiencia del cliente.
### Limitaciones

Las evaluaciones V1 y V2 utilizaron el mismo conjunto de casos. Debido a que los resultados de V1 fueron utilizados para orientar las mejoras del prompt, V2 no constituye una prueba ciega independiente.

La ausencia de confirmaciones inseguras de Gemini en V2 corresponde únicamente a la muestra evaluada y no garantiza la ausencia de errores comerciales en producción. La métrica de confirmación insegura mide específicamente los casos confirmados cuando la referencia esperaba otro estado.

Gemini presentó una menor exactitud general después de modificar el prompt, lo que refleja un compromiso entre exactitud y seguridad comercial. También presentó un error técnico cuyo costo no estuvo disponible.

Se recomienda mantener supervisión humana, ampliar el conjunto de evaluación con casos independientes y monitorear continuamente el comportamiento del sistema antes de su implementación comercial.

## 7. Despliegue, Git y reproducibilidad

Docker Compose levanta API y MLflow; datos oficiales por montaje solo lectura y credenciales por entorno. MLflow persiste en volumen. Git versiona el código, dependencias directas, casos propios y evidencia. No se suben los Parquet ni las credenciales. Se registra SHA-256 de los cinco archivos y del conjunto de casos, hash del prompt y commit Git. La dependencia directa se fija por versión; el bloqueo completo de dependencias transitivas requiere capturar `pip freeze` tras instalar el entorno real.

Ramas funcionales y commits atómicos como en sesión 2. La integración de estas ramas dependientes se hará con merge commits para mantener la ascendencia y diffs incrementales; no se reescribe el historial publicado. CI ejecuta pruebas sin OpenRouter ni datos oficiales. Los PR se crearán realmente en GitHub, no se simulan aprobaciones.

No se incluye Airflow porque la solicitud es síncrona y no requiere un DAG programado; no se exige DVC porque el equipo docente provee los archivos y solicita excluirlos del repositorio. No se incluye MCP en la ruta crítica: la sesión 8 recomienda herramientas locales para una aplicación y MCP cuando varios clientes LLM necesitan descubrir las mismas herramientas. FastAPI cubre el contrato actual sin añadir otro proceso.

## Referencias técnicas

- Presentaciones del curso: sesiones 2 (Git), 4 (MLflow), 5 (Docker/FastAPI), 6 (LangChain), 8 (MCP) y enunciado de Lab 3.
- ChatOpenRouter: https://reference.langchain.com/python/langchain-openrouter/chat_models/ChatOpenRouter
- MLflow Tracing: https://mlflow.org/docs/latest/api_reference/python_api/mlflow.html
