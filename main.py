import asyncio
import json
from pathlib import Path

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from graph import build_graph

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "checkpoints.sqlite"
TRACE_PATH = BASE_DIR / "traces" / "ejemplo_traza.json"

def serialize_message(message) -> dict:
    data = {
        "tipo": message.__class__.__name__,
        "contenido": message.content,
    }

    tool_calls = getattr(message, "tool_calls", None)
    if tool_calls:
        data["tool_calls"] = [
            {"nombre": call["name"], "argumentos": call["args"]}
            for call in tool_calls
        ]

    name = getattr(message, "name", None)
    if name:
        data["herramienta"] = name

    return data

async def preguntar(graph, thread_id: str, pregunta: str, traza: list) -> None:
    print(f"\n{'=' * 60}")
    print(f"Usuario: {pregunta}")

    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 10,
    }

    resultado = await graph.ainvoke(
        {"messages": [HumanMessage(content=pregunta)]},
        config=config,
    )

    for mensaje in resultado["messages"]:
        tipo = mensaje.__class__.__name__
        tool_calls = getattr(mensaje, "tool_calls", None)

        if tool_calls:
            for call in tool_calls:
                print(f"  [{tipo}] Llama a: {call['name']}({call['args']})")
        elif tipo == "ToolMessage":
            print(f"  [Herramienta: {mensaje.name}] devuelve: {mensaje.content}")
        elif mensaje.content:
            print(f"  [{tipo}] {mensaje.content}")

    traza.append({
        "thread_id": thread_id,
        "pregunta": pregunta,
        "mensajes": [serialize_message(m) for m in resultado["messages"]],
    })

async def main() -> None:
    traza: list = []

    async with AsyncSqliteSaver.from_conn_string(str(DB_PATH)) as checkpointer:
        graph = build_graph(checkpointer)

        thread_id = "cliente-102-sesion-1"

        await preguntar(
            graph,
            thread_id,
            "¿Cuántos pedidos tuvo el cliente 102 y cuál fue el total?",
            traza,
        )

        await preguntar(
            graph,
            thread_id,
            "¿Y qué productos incluyó el último?",
            traza,
        )

        await preguntar(
            graph,
            thread_id,
            "¿Cuántos pedidos tiene el cliente 999?",
            traza,
        )

        TRACE_PATH.parent.mkdir(parents=True, exist_ok=True)
        TRACE_PATH.write_text(
            json.dumps(traza, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        print(f"\n{'=' * 60}")
        print(f"Traza guardada en: {TRACE_PATH}")

if __name__ == "__main__":
    asyncio.run(main())