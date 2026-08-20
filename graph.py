import os

from dotenv import load_dotenv
from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from tools import buscar_detalle_pedido, buscar_pedidos

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise RuntimeError("Falta OPENROUTER_API_KEY en el archivo .env")

TOOLS = [buscar_pedidos, buscar_detalle_pedido]

llm = ChatOpenAI(
    model="openai/gpt-4o-mini",
    api_key=api_key,
    base_url="https://openrouter.ai/api/v1",
    temperature=0,
).bind_tools(TOOLS)

SYSTEM_PROMPT = SystemMessage(
    content="""
    Sos un asistente que responde preguntas sobre pedidos de clientes.

    Reglas:
    1. Usá las herramientas disponibles para consultar datos reales.
       No inventes cantidades, montos ni productos.
    2. Si una herramienta devuelve un error (por ejemplo, cliente o
       pedido inexistente), no lo ignores: pedile una aclaración al
       usuario, o corregí el dato e intentá de nuevo si podés inferirlo.
    3. Respondé en español, de forma breve y clara.
    """
)

class AgentState(MessagesState):
    """Estado del agente: hereda la lista de mensajes acumulada de MessagesState."""

async def call_model(state: AgentState) -> dict:
    messages = state["messages"]

    if not any(isinstance(message, SystemMessage) for message in messages):
        messages = [SYSTEM_PROMPT, *messages]

    response = await llm.ainvoke(messages)

    return {"messages": [response]}

def build_graph(checkpointer):
    graph_builder = StateGraph(AgentState)

    graph_builder.add_node("agent", call_model)
    graph_builder.add_node("tools", ToolNode(TOOLS))

    graph_builder.set_entry_point("agent")

    graph_builder.add_conditional_edges("agent", tools_condition)
    graph_builder.add_edge("tools", "agent")

    return graph_builder.compile(checkpointer=checkpointer)