# Pre-entrega 5: Agente de razonamiento cíclico con memoria persistente

Agente conversacional construido con LangGraph que decide de forma autónoma qué herramientas invocar, razona en ciclo sobre los resultados y recuerda el contexto de la sesión gracias a un checkpointer persistente en SQLite.

El agente responde consultas sobre pedidos de clientes de una base de datos simulada. No hay rutas `if/else` que decidan qué herramienta usar: la elección la toma el modelo leyendo los docstrings de cada herramienta.

## Funcionalidades

- Grafo de estado (`StateGraph`) que hereda de `MessagesState`.
- Ciclo ReAct: el nodo de herramientas siempre retorna al nodo del modelo.
- Arista condicional con `tools_condition` para decidir entre invocar una herramienta o finalizar.
- Dos herramientas propias declaradas con `@tool` y docstrings descriptivos.
- Manejo de errores dentro de las herramientas: en vez de lanzar excepciones, devuelven un diccionario con `error` y valores válidos para que el agente pueda pedir aclaración.
- Persistencia con `AsyncSqliteSaver`: el agente recuerda interacciones previas dentro del mismo `thread_id`.
- `recursion_limit` de 10 pasos para evitar bucles infinitos.
- Ejecución asíncrona de punta a punta (`asyncio`, `ainvoke`).
- Tipado estático con type hints.
- Traza de razonamiento exportada a `traces/ejemplo_traza.json`.

## Estructura

```text
preentrega_5_agente/
├── traces/
│   └── ejemplo_traza.json
├── database.py
├── tools.py
├── graph.py
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

El archivo `checkpoints.sqlite` se genera automáticamente en la primera ejecución y no se incluye en el repositorio.

## Instalación

Crear un entorno virtual:

```powershell
python -m venv .venv
```

Activarlo en PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Instalar las dependencias:

```powershell
python -m pip install -r requirements.txt
```

## Configuración

Crear un archivo `.env` en la raíz del proyecto:

```env
OPENROUTER_API_KEY=tu_clave_de_openrouter
```

La clave real no se sube al repositorio porque `.env` está incluido en `.gitignore`.

## Ejecución

```powershell
python .\main.py
```

El programa ejecuta tres consultas consecutivas sobre el mismo `thread_id` y guarda la traza completa en `traces/ejemplo_traza.json`.

## Arquitectura del grafo

```text
        ┌─────────┐
        │  START  │
        └────┬────┘
             ↓
        ┌─────────┐
   ┌───→│  agent  │  (call_model → llm.bind_tools)
   │    └────┬────┘
   │         ↓
   │   tools_condition
   │      ╱      ╲
   │  pidió       no pidió
   │  tool         tool
   │    ↓             ↓
   │ ┌───────┐    ┌─────┐
   └─┤ tools │    │ END │
     └───────┘    └─────┘
```

El nodo `agent` invoca al modelo con las herramientas vinculadas. `tools_condition` inspecciona la última respuesta: si contiene `tool_calls`, deriva al nodo `tools`; si no, el grafo termina. El nodo `tools` siempre retorna a `agent`, lo que cierra el ciclo y permite el razonamiento multi-paso.

## Herramientas

### `buscar_pedidos(cliente_id: int)`

Devuelve la cantidad de pedidos de un cliente, el total gastado y el detalle de cada pedido. Si el cliente no existe, devuelve `error` junto con la lista de `clientes_validos`.

### `buscar_detalle_pedido(pedido_id: int)`

Devuelve el detalle completo de un pedido puntual, incluyendo los productos. Si el pedido no existe, devuelve `error` junto con la lista de `pedidos_validos`.

## Ejemplo de ejecución

### Consulta 1: razonamiento con herramienta

```text
Usuario: ¿Cuántos pedidos tuvo el cliente 102 y cuál fue el total?
  [AIMessage] Llama a: buscar_pedidos({'cliente_id': 102})
  [Herramienta: buscar_pedidos] devuelve: {"pedidos": 3, "total": 14500, "detalle": [...]}
  [AIMessage] El cliente 102 tuvo un total de 3 pedidos, con un monto total de 14.500.
```

### Consulta 2: memoria persistente y segunda herramienta

La pregunta no menciona ni el cliente ni el número de pedido. El agente recupera el contexto desde el checkpointer e infiere que "el último" corresponde al pedido 4003.

```text
Usuario: ¿Y qué productos incluyó el último?
  [AIMessage] Llama a: buscar_detalle_pedido({'pedido_id': 4003})
  [Herramienta: buscar_detalle_pedido] devuelve: {"pedido_id": 4003, "productos": ["Escritorio", "Lámpara LED"], ...}
  [AIMessage] El último pedido del cliente 102, realizado el 30 de julio de 2026,
  incluyó los siguientes productos: "Escritorio" y "Lámpara LED".
```

### Consulta 3: ciclo de retorno ante un error

```text
Usuario: ¿Cuántos pedidos tiene el cliente 999?
  [AIMessage] Llama a: buscar_pedidos({'cliente_id': 999})
  [Herramienta: buscar_pedidos] devuelve: {"error": "No se encontró el cliente 999.",
  "clientes_validos": [101, 102]}
  [AIMessage] No se encontró el cliente 999. ¿Podrías verificar el ID del cliente?
  Los clientes válidos son 101 y 102.
```

En lugar de inventar una respuesta o cortar la ejecución, el agente interpreta el error devuelto por la herramienta y pide una aclaración al usuario.

## Decisiones técnicas

Las herramientas nunca lanzan excepciones ante datos inexistentes. Devuelven un diccionario con la clave `error` y las opciones válidas, de modo que el resultado vuelve al nodo `agent` como un `ToolMessage` legible y el modelo puede decidir cómo continuar. Este es el mecanismo que habilita el ciclo de retorno.

Se utiliza `AsyncSqliteSaver` en lugar de `SqliteSaver` para mantener la coherencia con la ejecución asíncrona del grafo y evitar operaciones bloqueantes dentro del event loop.

El `SystemMessage` se inyecta únicamente si todavía no está presente en el estado, ya que `call_model` se ejecuta en cada vuelta del ciclo y el estado se acumula mediante el reducer de `MessagesState`.

El `recursion_limit` se fija en 10 al invocar el grafo para acotar el costo máximo de cada consulta y prevenir bucles infinitos entre los nodos `agent` y `tools`.
