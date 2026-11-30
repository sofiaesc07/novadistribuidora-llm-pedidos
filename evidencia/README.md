# Evidencias del Laboratorio 3

Las evidencias corresponden a ejecuciones reales del asistente NovaDistribuidora mediante Docker, FastAPI, OpenRouter, LangChain y MLflow.

## Resultados experimentales

- `piloto/`: evaluación piloto posterior a la corrección del catálogo.
- `completa/`: evaluación completa V1, con 104 casos por modelo.
- `completa_v1/`: respaldo de la evaluación completa V1, pendiente de comprobación de integridad.
- `criticos/`: reevaluación dirigida V2, con seis casos críticos por modelo.
- `verificacion_reglas.json`: comprobación de coherencia determinista de los 104 casos de referencia.
- `dependencias_entorno.txt`: versiones de las dependencias instaladas en el contenedor.

## Capturas

- `pr1_mlflow_pedido_exitoso.png`: evidencia de una solicitud procesada correctamente.
- `pr2_mlflow_errores_iniciales.png`: registro de errores durante el desarrollo.
- `pr3_pruebas_fallback.png`: pruebas automatizadas de resiliencia.
- `pr4_comparacion_final.png`: comparación de la evaluación completa en MLflow.
- `pr4_comparacion_piloto.png`: comparación experimental piloto.

## Resumen

- 34 pruebas automatizadas aprobadas.
- 84 casos docentes y 20 casos propios.
- 208 interpretaciones en la evaluación completa V1.
- 12 interpretaciones en la reevaluación de casos críticos V2.
- Dos modelos evaluados independientemente.
- Costo de la evaluación completa: USD 0.11821537.
- Modelo seleccionado: Gemini 2.5 Flash.
- Modelo alternativo: GPT-4o mini.

La evaluación completa corresponde al commit `6cf39624249bdd831d4a924496dcc8e463772967`.

La evaluación dirigida V2 corresponde al commit `3867075e4b518f0ed98b7b71b41f48a525c4ae67`.

Los resultados de V1 y V2 corresponden a diferentes versiones del prompt y no deben interpretarse como métricas de una misma ejecución. Las limitaciones y la selección del modelo se documentan en `DECISIONES.md`.