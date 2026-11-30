# Evaluación

`casos_propios.jsonl` usa el mismo contrato que `mensajes_dev.jsonl`: `id`, `tipo`, `entrada`, `esperado`. Los 20 casos se redactaron con los datos oficiales y sus etiquetas se calcularon antes de ejecutar modelos. Incluyen inyección, repetición, ambiguos, fuera de alcance, corrección, conversiones exactas/no exactas, escalas, agotados, sustituciones, crédito, límite horario e historial.

`verificar_referencias.py` comprueba coherencia de etiquetas y reglas deterministas. `scorers.py` mide exactitud por componente y completa. `comparar.py` ejecuta ambos modelos sobre las mismas entradas, conserva el resultado de cada caso como métrica y registra trazas. El CSV no incluye mensajes ni respuestas completas para evitar publicar datos docentes. Los runs y trazas locales permiten análisis detallado.

Ejecutar desde la raíz según README.md. La corrida de tres casos sirve solo como prueba de conectividad; no fundamenta la decisión final.
