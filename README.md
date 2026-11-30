# NovaDistribuidora | Laboratorio 3

Asistente de toma de pedidos por WhatsApp. Product Development, Maestría en Data Science, Universidad Galileo.

## Arquitectura

```mermaid
flowchart TD
  A[Solicitud HTTP] --> B[FastAPI y Pydantic]
  B --> C[LangChain: ChatOpenRouter]
  D[Catálogo y alias] --> C
  C --> E[Interpretación estructurada]
  E --> F[Reglas de negocio Python]
  D --> F
  G[Clientes, escalas e historial] --> F
  F --> H[Respuesta contractual y mensaje]
  C -. métricas .-> I[MLflow]
  F -. trazas .-> I
```

El LLM extrae intención, referencias, cantidades y operaciones. Las decisiones de negocio son código determinista. El servicio no envía WhatsApp, no descuenta inventario ni modifica saldos.

## Resultados del laboratorio

El asistente utiliza Gemini 2.5 Flash como modelo principal y GPT-4o mini como modelo alternativo. La selección se fundamenta en experimentos registrados en MLflow.

- 34 pruebas automatizadas aprobadas.
- 84 casos docentes y 20 casos propios verificados.
- 416 casos evaluados entre las dos evaluaciones completas.
- 12 casos evaluados en experimentos piloto.
- 12 casos evaluados en la reevaluación dirigida de casos críticos.
- Validación estructurada mediante Pydantic.
- Recuperación de respuestas JSON inválidas.
- Fallback automático entre modelos.
- Validación determinista de reglas comerciales.

### Resultados experimentales

| Métrica | GPT V1 | GPT V2 | Gemini V1 | Gemini V2 |
|---|---:|---:|---:|---:|
| Exactitud completa | 70.19 % | 72.12 % | 59.62 % | 52.88 % |
| Exactitud propia | 75 % | 80 % | 80 % | 90 % |
| Confirmaciones inseguras | 6 | 3 | 2 | 0 |
| Latencia promedio | 2.342 s | 2.598 s | 1.611 s | 2.097 s |
| Costo promedio USD | 0.000407 | 0.000438 | 0.000730 | 0.000823 |

Se seleccionó Gemini 2.5 Flash como modelo principal, priorizando la reducción del riesgo comercial y la latencia. GPT-4o mini se mantiene como modelo alternativo por su menor costo y mayor exactitud general.

Las evaluaciones permitieron identificar oportunidades de mejora en el catálogo y las instrucciones de extracción. Los resultados corresponden a un proceso iterativo de desarrollo y no constituyen una validación independiente de producción.

Los detalles experimentales y las limitaciones se encuentran en `DECISIONES.md`.

### Evidencias

- `evidencia/piloto/`: piloto posterior a la corrección del catálogo.
- `evidencia/completa_v1/`: evaluación completa del prompt inicial.
- `evidencia/criticos/`: evaluación dirigida del prompt mejorado.
- `evidencia/completa/`: evaluación completa del prompt mejorado V2.

### Resultados experimentales

| Métrica de evaluación completa V1 | GPT-4o mini | Gemini 2.5 Flash |
|---|---:|---:|
| Exactitud completa | 70.19 % | 59.62 % |
| Exactitud propia | 75 % | 80 % |
| Confirmaciones inseguras | 6 | 2 |
| Latencia promedio | 2.342 s | 1.611 s |
| Costo promedio USD | 0.00040658 | 0.00073011 |

Después de identificar los errores críticos se mejoró el prompt. En la reevaluación dirigida V2, Gemini obtuvo 5 de 6 casos correctos y ninguna confirmación insegura. GPT-4o mini obtuvo 3 de 6 casos correctos y dos confirmaciones inseguras.

Se priorizó Gemini por su comportamiento frente a los riesgos comerciales y su menor latencia. La evaluación completa corresponde a V1, por lo que no se atribuyen sus métricas generales al prompt actualizado.

Los resultados, archivos CSV, capturas y detalles de la decisión se encuentran en `evidencia/` y `DECISIONES.md`.

## 1. Preparación (Windows PowerShell)

Requisitos: Git y Docker Desktop. La evaluación también puede ejecutarse con Python 3.11 o 3.12 fuera de Docker.

Colocar el contenido del ZIP docente en la raíz del repositorio (no anidar otra carpeta):

```text
 datos/productos.parquet
 datos/sinonimos.parquet
 datos/precios_escala.parquet
 datos/clientes.parquet
 datos/historial_pedidos.parquet
 ejemplos/mensajes_dev.jsonl
 politicas.md
 catalogo_problemas.md
```

Los datos, políticas docentes y credenciales están excluidos de Git y del contexto Docker. Crear `.env`:

```powershell
Copy-Item .env.example .env
notepad .env
```

Completar `OPENROUTER_API_KEY` con una clave propia, conservar los dos modelos iniciales y guardar. Configurar los modelos con IDs válidos de OpenRouter. No guardar la clave en Git, no pegarla en chats y no mostrarla en capturas.

Si el Laboratorio 2 todavía usa los puertos 8000 o 5000, detenerlo desde su propia carpeta con `docker compose down`, sin `-v` para no perder volúmenes.

## 2. Arrancar API y MLflow

```powershell
docker compose up -d --build
docker compose ps
docker compose logs --tail 100 api mlflow
Invoke-RestMethod http://localhost:8000/health
```

Swagger: http://localhost:8000/docs. MLflow: http://localhost:5000.

La API espera los Parquet en `/app/datos`, montados solo lectura. MLflow usa un volumen persistente. Dentro de Docker la URI es `http://mlflow:5000`; desde Windows es `http://localhost:5000`.

## 3. Contrato y ejemplo de solicitud

`POST /v1/pedidos/interpretar`

```powershell
$body = @{cliente_id='C001'; fecha_hora='2026-11-23T15:20'; mensajes=@('Buenas, mándeme 2 fardos de kola 600, una caja de aceite','y 48 latas de energía max')} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/v1/pedidos/interpretar -ContentType 'application/json; charset=utf-8' -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) | ConvertTo-Json -Depth 10
```

Resultado esperado del anexo: B01 x2, B11 x4, total Q840, entrega 2026-11-26, revisión por aceite ambiguo (A06/A07). El mensaje puede variar, pero no sus hechos.

`GET /health` devuelve HTTP 200 con estado `ok` o `degradado`. Cliente inexistente: HTTP 404. Cuerpo inválido: HTTP 422. Si OpenRouter falla o no devuelve una estructura válida: HTTP 503, sin inventar un pedido.

## 4. Pruebas y fallo de MLflow

```powershell
docker compose exec api python -m pytest -q
docker compose stop mlflow
Invoke-RestMethod http://localhost:8000/health
# Repetir el POST anterior: debe seguir funcionando mientras OpenRouter esté disponible.
docker compose start mlflow
Invoke-RestMethod http://localhost:8000/health
```

El healthcheck de Docker comprueba que la API responde, no exige MLflow. Las trazas válidas y las solicitudes de interpretación rechazadas se envían cuando MLflow está disponible. No se garantiza recuperar trazas durante una caída o saturación de la cola. No se trazan las llamadas periódicas de salud.

## 5. Evaluación reproducible (método recomendado: Docker)

Ejecutar después de integrar el código en Git. No es necesario instalar Python en Windows. Las siguientes llamadas montan solo las carpetas necesarias; el comando completo consume créditos de OpenRouter. Primero probar con tres casos por modelo:

```powershell
$commit = git rev-parse HEAD
$ejemplos = "$($PWD.Path)/ejemplos:/app/ejemplos:ro"
$evidencia = "$($PWD.Path)/evidencia:/app/evidencia"
docker compose run --rm -v $ejemplos -v $evidencia api python -m evaluacion.verificar_referencias
docker compose run --rm -v $ejemplos -v $evidencia api python -m evaluacion.comparar --commit $commit --limit 3
# Si los modelos responden y hay métricas/costos, ejecutar el conjunto completo:
docker compose run --rm -v $ejemplos -v $evidencia api python -m evaluacion.comparar --commit $commit
```

Alternativa local:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluacion.verificar_referencias
$commit = git rev-parse HEAD
.\.venv\Scripts\python.exe -m evaluacion.comparar --commit $commit
```

Si solo está instalado Python 3.11, reemplazar `py -3.12` por `py -3.11`. La API usa Python 3.12 en Docker.

Se evalúan los 84 casos docentes y 20 casos propios (104 por modelo). Las etiquetas propias se fijaron antes de consultar a los LLM, a partir de las políticas y del catálogo. No deben modificarse para favorecer un modelo. El conjunto docente es desarrollo, no prueba ciega; se reporta exactitud por origen. `evaluacion/verificar_referencias.py` verifica coherencia aritmética y de calendario, no comprensión de lenguaje.

El experimento `novadistribuidora-evaluacion` contiene un run por alternativa, parámetros, métricas y CSV por caso. `novadistribuidora-trazas` contiene las solicitudes y sus spans. En `evidencia/` se generan:

- `verificacion_reglas.json`: validación determinista de referencias.
- `comparacion.json`: resultados agregados de la ejecución.
- CSV por modelo: aciertos por componente, latencia, tokens, costo observado/estimado y error de ejecución.

La exactitud completa exige coincidencia de todos los componentes puntuados (estado, líneas, total, fecha, motivos, pendientes por motivo/opciones y sustituciones). La redacción literal de pendientes y confirmación al cliente se revisa cualitativamente. El costo real se usa si OpenRouter lo reporta; en caso contrario se calcula una estimación usando tokens y tarifa pública consultada al inicio. La cobertura de costo se reporta, no se sustituye un costo desconocido por cero. La latencia de evaluación incluye extracción y cálculo, no la exportación de trazas; la latencia del endpoint también puede incluir transporte y la verificación de MLflow.

## 6. Elegir modelo y preparar entrega

1. Comparar exactitud completa, exactitud propia, tasa de error y confirmaciones inseguras (confirmado cuando debía revisarse o estar fuera de alcance). Revisar ejemplos de error. Una confirmación insegura exige análisis y corrección antes de declarar el modelo listo.
2. Si ambos modelos son comparables en calidad y seguridad, considerar menor p95 y costo medio. No elegir por una sola métrica.
3. Documentar la decisión con los `run_id`, resultados y limitaciones en `DECISIONES.md`. Si gana el modelo alternativo, actualizar `.env.example` (intercambiar los modelos), ajustar `.env` y recrear API.
4. Capturar en MLflow comparación de los dos runs, una evaluación por caso y una traza de un caso propio con los spans. Capturar la prueba de caída de MLflow. Guardar en `evidencia/`, sin credenciales ni datos personales.
5. Confirmar que no se versionan datos oficiales: `git status --short`, `git ls-files` y `git check-ignore datos/productos.parquet .env`.
6. Integrar las evidencias y decisión final mediante PR. Después crear el tag `entrega-lab3` sobre `main`.

No se incluyen resultados de OpenRouter ni capturas simuladas en el código inicial. La corrida real y la selección de modelo son pasos obligatorios antes de la entrega.

Para apagar sin borrar datos de MLflow:

```powershell
docker compose down
```
