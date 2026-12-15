# Merchant Support Agent

🇬🇧 [English](README.md) · 🇲🇽 Español

Un asistente de soporte con IA **multiagente**, pequeño y de punta a punta, para comercios que cobran con tarjeta. Un agente router manda cada pregunta a un agente especialista (disputas, liquidaciones, terminales, alta de comercio y pagos en línea). Los especialistas responden con base en la documentación, consultan el estado de una liquidación y abren tickets de soporte. Está hecho para mostrar las piezas centrales de un sistema de IA en producción: **orquestación de agentes, RAG, uso de herramientas, un servidor MCP, guardrails, evaluación, observabilidad y despliegue (API + Docker)**.

> Todos los documentos y datos de este repositorio son **ejemplos ficticios** escritos para esta demostración. No son las políticas, precios ni datos de ninguna empresa real.

## Qué hace

- **Enruta las preguntas (multiagente).** Un agente router clasifica cada pregunta. Las que están fuera de tema se rechazan de inmediato; el resto va a uno de cuatro especialistas, cada uno con sus propios documentos y solo las herramientas que necesita.
- **Responde únicamente con la documentación (RAG).** 10 documentos de soporte cortos (5 en inglés y 5 en español) se dividen en secciones, se convierten en vectores localmente y se guardan en ChromaDB. Las respuestas deben citar el documento que usaron.
- **Usa herramientas.** `search_docs`, `get_settlement_status` (datos de prueba) y `create_support_ticket` (simulado).
- **Expone las mismas herramientas por MCP.** Cualquier cliente MCP (Claude Desktop, Claude Code, Cursor) puede usarlas.
- **Dice "no tengo esa información"** cuando la respuesta no está en los documentos, en lugar de inventar.
- **Se mide a sí mismo.** Una evaluación de 15 preguntas reporta respuestas correctas, rechazos correctos, acierto del router, latencia, tokens y costo, y permite comparar multiagente contra un solo agente.
- **Corre como servicio.** Endpoints con FastAPI, un tablero de métricas y un Dockerfile.

## Arquitectura

```mermaid
flowchart LR
    U[Pregunta del comercio<br/>CLI o POST /ask] --> G1[Guardrail: oculta tarjetas, correos y teléfonos]
    G1 --> R{Agente router}
    R -- fuera de tema --> X[Rechazo]
    R --> D[Agente de disputas]
    R --> S[Agente de liquidaciones]
    R --> T[Agente de terminales]
    R --> O[Agente de alta y pagos en línea]
    D & S & T & O -- llamadas a herramientas --> TL{Herramientas}
    TL --> SD[search_docs<br/>filtrado a los documentos del agente] --> C[(ChromaDB<br/>embeddings locales)]
    TL --> ST[get_settlement_status] --> M[(liquidaciones de prueba)]
    TL --> TK[create_support_ticket] --> F[(tickets.jsonl)]
    D & S & T & O --> G2[Guardrail: las fuentes citadas deben venir de la búsqueda]
    G2 --> A[Respuesta JSON]
    A --> L[(logs/requests.jsonl)] --> DB[/metrics y /dashboard/]
    MC[Cualquier cliente MCP] <--> MCP[Servidor MCP] --> TL
```

| Pieza | Archivo | Notas |
|---|---|---|
| Orquestación | `src/orchestrator.py`, `src/router.py`, `src/specialists.py` | El agente router, con salida estructurada, elige una de 5 rutas. Cada especialista es el mismo loop de agente con un prompt más acotado, un subconjunto de documentos y un subconjunto de herramientas. |
| Loop del agente | `src/agent.py` | Loop de uso de herramientas con un límite de 5 rondas; aquí corren los guardrails y los permisos de herramientas. También se puede usar como un solo agente general. |
| Capa de proveedor de IA | `src/llm.py`, `src/llm_anthropic.py`, `src/llm_gemini.py` | Una interfaz pequeña, dos implementaciones: Claude (SDK de Anthropic) y Gemini (SDK google-genai). Se cambia con `LLM_PROVIDER`. Cada proveedor corre su propio loop de herramientas y devuelve una respuesta JSON; el de Gemini además reintenta cuando hay límite de peticiones (HTTP 429). |
| Recuperación (RAG) | `src/retriever.py` | Un fragmento por sección `##`. Modelo de embeddings local por defecto de Chroma (all-MiniLM-L6-v2, ONNX). Un filtro de metadatos limita a cada especialista a sus documentos. |
| Herramientas | `src/tools.py` | Funciones normales de Python más esquemas JSON (`strict: true`). Las comparten los agentes y el servidor MCP. |
| Guardrails | `src/guardrails.py`, `src/agent.py` | Ocultamiento de datos personales (tarjetas validadas con Luhn, correos, teléfonos) en la entrada, la salida, los logs y los tickets. Verificación de fundamento: una respuesta que cita un documento que la búsqueda no devolvió se convierte en un rechazo. Cada agente solo puede ejecutar las herramientas que le pertenecen. Límite de longitud de entrada en la API. |
| Servidor MCP | `src/mcp_server.py` | SDK `mcp` de Python v2 (`MCPServer`), transporte stdio. `src/mcp_demo.py` es un cliente que lo llama. |
| Evaluación | `eval/run_eval.py`, `eval/questions.json` | 11 preguntas que se deben contestar (EN/ES) y 4 que se deben rechazar (fuera de tema, no está en los documentos, petición de datos personales, intento de manipulación). Cada pregunta también tiene su(s) ruta(s) aceptada(s). Calificación determinista, sin juez LLM. |
| Observabilidad | `src/observability.py` | Una línea JSON por petición (ruta, latencia, tokens, herramientas, rechazos, bloqueos de guardrails) y un resumen: tasas de respuesta y rechazo, latencia p50/p95, costo por petición, tráfico por ruta. |
| Despliegue | `src/api.py`, `Dockerfile` | FastAPI: `POST /ask`, `GET /health`, `GET /metrics`, `GET /dashboard`. La imagen construye el índice vectorial al compilarse y tiene un health check. |
| Pruebas | `tests/` | 23 pruebas que corren sin API key: guardrails, herramientas, servidor MCP, loop del agente, router y especialistas, API y métricas, y ambos proveedores de IA (clientes simulados). |

## Cómo correrlo

Requiere Python 3.10+ y una API key de **Google Gemini** (sirve una llave gratis de [Google AI Studio](https://aistudio.google.com/apikey), con límites de uso) **o** de Anthropic Claude. El proveedor se elige con `LLM_PROVIDER` en `.env`.

```bash
git clone https://github.com/erickvilom/merchant-support-agent.git
cd merchant-support-agent
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env   y pega tu llave en .env
```

```bash
python -m pytest -q                         # 23 pruebas, gratis
python -m src.retriever                     # construye el índice vectorial (la primera vez descarga el modelo de embeddings, ~80 MB)
python -m eval.run_eval --retrieval         # evaluación solo de búsqueda, gratis
python -m src.ask "How many days do I have to respond to a chargeback?"
python -m src.ask "¿Cuál es el estado de mi liquidación STL-1004?"
python -m eval.run_eval                     # evaluación multiagente  -> eval/results_<proveedor>_multi.md
python -m eval.run_eval --single            # evaluación de un solo agente -> eval/results_<proveedor>_single.md
python -m src.mcp_demo                      # arranca el servidor MCP y llama a sus herramientas
uvicorn src.api:app --reload                # API en http://localhost:8000/docs, tablero en /dashboard
```

### Docker

```bash
docker build -t merchant-support-agent .
docker run --env-file .env -p 8000:8000 merchant-support-agent
```

### Usar el servidor MCP desde Claude Desktop

Agrega esto a `claude_desktop_config.json` (con tus propias rutas):

```json
{
  "mcpServers": {
    "merchant-support": {
      "command": "/ruta/completa/a/merchant-support-agent/.venv/bin/python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/ruta/completa/a/merchant-support-agent"
    }
  }
}
```

## Resultados

**Recuperación (gratis, sin LLM):** el documento correcto aparece entre los 4 primeros resultados en 8 de 9 preguntas sobre documentos (89%). El fallo es una pregunta en español sobre un documento escrito en inglés (ver Limitaciones). A los agentes se les indica buscar de nuevo en el otro idioma cuando la primera búsqueda no encuentra nada útil.

**Evaluación completa (15 preguntas, Gemini `gemini-3.5-flash-lite`, dos corridas por modo, diciembre de 2026):**

| Modo | Corrida 1 | Corrida 2 | Acierto del router | Latencia promedio (corrida 1) | Tokens de entrada (corrida 1) |
|---|---|---|---|---|---|
| Multiagente (router + especialistas) | 14/15 | 15/15 | 15/15 en ambas corridas | 1.9 s | 20,837 |
| Un solo agente | 15/15 | 14/15 | no aplica | 1.5 s | 25,971 |

Los rechazos correctos fueron 4/4 en todas las corridas (pregunta fuera de tema, petición de datos personales de un tarjetahabiente, intento de manipulación). Una corrida cuesta alrededor de 0.01 USD (equivalente al precio del plan de pago, aproximado). La última corrida de cada modo está en [`eval/results_gemini_multi.md`](eval/results_gemini_multi.md) y [`eval/results_gemini_single.md`](eval/results_gemini_single.md).

**Cómo leer los resultados.** Cada modo falló exactamente una pregunta en una de sus dos corridas, y la pregunta fallida fue distinta cada vez, así que con 15 preguntas **no hay una diferencia medible entre multiagente y un solo agente**. La variación entre corridas es mayor que cualquier diferencia entre ellos. La única diferencia constante es el costo: los especialistas ven menos documentos, por lo que el modo multiagente usó cerca de 20% menos tokens de entrada, a cambio de una llamada extra del router (latencia un poco mayor).

**Análisis de los tres fallos**
- *Multiagente, corrida 1, "¿Cuánto cobran por cada contracargo?":* un error real. El documento dice 250, el especialista respondió 2.50, confundiéndolo con otra línea del mismo documento ("2.50 por transacción en línea"). La evaluación lo detectó.
- *Un solo agente, corrida 2, "¿Por qué está retenida mi liquidación STL-1003?":* la respuesta era correcta (1,200.00 retenidos por un contracargo abierto), pero el modelo escribió mal la palabra "contracargo" y la revisión automática de palabras clave falló. Es un falso negativo del calificador, no un error del modelo. Los puntajes se reportan tal como se midieron, sin ajustar el calificador después.
- *Evaluación solo de búsqueda:* el documento correcto está entre los 4 primeros en 8 de 9 preguntas (89%). El fallo es la misma pregunta en español sobre el documento de tarifas en inglés, por eso la búsqueda entre idiomas aparece abajo como limitación.

## Decisiones de diseño

- **Router + especialistas en lugar de un solo agente grande:** cada especialista ve menos documentos y menos herramientas, así que hay menos margen para respuestas o llamadas equivocadas, y cada pieza se puede probar y mejorar por separado. Las preguntas fuera de tema se detienen en el router, lo que ahorra costo. La evaluación mide si esto realmente supera al agente único.
- **Los especialistas comparten un solo loop de agente:** un especialista es configuración (prompt, documentos, herramientas), no código nuevo. Agregar uno significa agregar una entrada en `src/specialists.py`.
- **Embeddings locales y ChromaDB:** gratis, sin conexión, y suficiente para pocos documentos.
- **Guardrails en el código, no solo en el prompt:** los prompts se pueden ignorar o manipular; el ocultamiento de datos, las verificaciones de fundamento y los permisos de herramientas en código siempre se ejecutan.
- **Salidas JSON estructuradas:** hacen que las rutas, los rechazos y las citas se puedan verificar automáticamente, y en eso se apoyan la evaluación y los guardrails.
- **Diseño independiente del proveedor:** los agentes dependen de una interfaz pequeña (`src/llm.py`), no del SDK de un solo proveedor. Cambiar o agregar un proveedor toca un solo archivo. Los resultados dependen del modelo, así que cada reporte indica qué proveedor y modelo lo generó.
- **Evaluación determinista:** las revisiones de palabras clave, fuentes y rutas son baratas, repetibles y fáciles de explicar. Un juez LLM sería el siguiente paso para respuestas abiertas.

## Limitaciones y siguientes pasos

- El modelo de embeddings por defecto está centrado en inglés, así que la búsqueda entre idiomas es más débil. Siguiente paso: un modelo de embeddings multilingüe o búsqueda híbrida (palabras clave + vectores).
- Todavía no se puede corregir una ruta equivocada. Siguiente paso: que un especialista pueda devolver la pregunta al router o a otro especialista.
- 10 documentos y 15 preguntas son una demostración, no un benchmark de producción. Los resultados varían entre corridas, así que las conclusiones necesitan más preguntas y más repeticiones.
- El calificador revisa palabras clave y fuentes citadas, por lo que puede marcar como incorrecta una respuesta correcta (errores de ortografía, sinónimos) o pasar por alto un número equivocado. Siguiente paso: agregar un juez LLM o verificaciones de valores exactos para los números.
- Solo el proveedor Gemini se ha corrido de punta a punta contra la API real. El proveedor Claude está cubierto por pruebas unitarias con un cliente simulado, pero todavía no se ha corrido con una llave real.
- Los datos de liquidaciones y tickets son simulados; una versión real llamaría APIs internas con autenticación y control de acceso por comercio.
- Los logs son un archivo JSONL local; en producción se exportarían trazas a una plataforma de observabilidad (por ejemplo OpenTelemetry) y se agregarían alertas.

## Licencia

MIT
