# Contexto de desarrollo

## Producto

- NovaDistribuidora, asistente de interpretación de pedidos por WhatsApp, según el contrato del Laboratorio 3.
- El LLM interpreta y Python calcula. Nunca aceptar precios, descuentos o condiciones de crédito proporcionados por el usuario.
- Mantener el contrato de FastAPI y las validaciones de Pydantic.

## Modelos

- Modelo principal: `google/gemini-2.5-flash`.
- Modelo alternativo: `openai/gpt-4o-mini`.
- Utilizar LangChain y OpenRouter.
- Conservar las estrategias de recuperación JSON y fallback entre modelos.

## Seguridad y calidad

- No modificar ni publicar datos docentes o credenciales.
- No inventar productos, cantidades, precios ni condiciones comerciales.
- Conservar productos inexistentes y ambiguos como pendientes de revisión.
- Las pruebas automatizadas utilizan fixtures sintéticos.
- Mantener supervisión humana ante errores de interpretación y riesgos comerciales.

## Desarrollo y Git

- Cada rama entrega una funcionalidad.
- Utilizar commits descriptivos y Pull Requests.
- Revisar los cambios y ejecutar pytest antes de integrar.
- Mantener las dependencias directas versionadas.

## Evaluación y observabilidad

- No inventar métricas, capturas ni aprobaciones.
- Registrar modelo, configuración, commit, huella del prompt y huella de datos.
- Comparar modelos bajo las mismas condiciones experimentales.
- No modificar las etiquetas esperadas para favorecer los resultados.
- Diferenciar los resultados de la evaluación completa V1 y la evaluación dirigida V2.
- MLflow no debe ser una dependencia crítica para procesar pedidos.