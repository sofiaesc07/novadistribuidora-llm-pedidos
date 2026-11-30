# Evidencia del laboratorio

`verificacion_reglas.json` contiene una comprobación ejecutada sobre los 84 casos docentes y los 20 propios. Verifica fechas, crédito, disponibilidad, sustituciones, total y aritmética de las líneas esperadas; no representa una evaluación del LLM. La lectura inicial se realizó con un decodificador auxiliar de Parquet en el entorno de preparación, porque no se pudo instalar PyArrow; el script versionado permite reproducir el control con PyArrow.

La corrida real de OpenRouter generará `comparacion.json` y los CSV por modelo. Aún no hay métricas de calidad de interpretación, latencia real ni costos de OpenRouter en esta entrega inicial. No hay capturas inventadas. Añadir capturas de MLflow, caída de servicio y resultados reales antes del tag final. Usar casos propios en capturas y ocultar cualquier credencial.
