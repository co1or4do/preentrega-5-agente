from langchain_core.tools import tool

from database import PEDIDOS_DB

@tool
async def buscar_pedidos(cliente_id: int) -> dict:
    """
    Busca en la base de datos todos los pedidos de un cliente.

    Usá esta herramienta cuando el usuario pregunte cuántos pedidos hizo
    un cliente, cuánto gastó en total, o pida su historial de compras,
    identificando al cliente por su ID numérico.

    Args:
        cliente_id: identificador numérico del cliente.

    Returns:
        Si el cliente existe: un diccionario con "pedidos" (cantidad),
        "total" (suma de montos) y "detalle" (lista de pedidos con
        pedido_id, fecha y monto).
        Si no existe: un diccionario con "error" y "clientes_validos",
        para que puedas pedir aclaración o reintentar con un ID correcto.
    """

    pedidos = PEDIDOS_DB.get(cliente_id)

    if pedidos is None:
        return {
            "error": f"No se encontró el cliente {cliente_id}.",
            "clientes_validos": sorted(PEDIDOS_DB.keys()),
        }
    total = sum(pedido["monto"] for pedido in pedidos)

    detalle = [
        {"pedido_id": p["pedido_id"], "fecha": p["fecha"], "monto": p["monto"]}
        for p in pedidos
    ]

    return {
        "pedidos": len(pedidos),
        "total": total,
        "detalle": detalle,
    }

@tool
async def buscar_detalle_pedido(pedido_id: int) -> dict:
    """
    Busca el detalle completo de un pedido puntual: sus productos, fecha y monto.

    Usá esta herramienta cuando ya tengas el ID de un pedido específico
    (por ejemplo, obtenido antes con buscar_pedidos) y el usuario quiera
    saber qué productos incluyó ese pedido, o pida más detalle sobre
    "el último pedido" de un cliente.

    Args:
        pedido_id: identificador numérico del pedido.

    Returns:
        Si el pedido existe: un diccionario con "pedido_id", "cliente_id",
        "fecha", "monto" y "productos" (lista de strings).
        Si no existe: un diccionario con "error" y "pedidos_validos".
    """

    for cliente_id, pedidos in PEDIDOS_DB.items():
        for pedido in pedidos:
            if pedido["pedido_id"] == pedido_id:
                return {
                    "pedido_id": pedido["pedido_id"],
                    "cliente_id": cliente_id,
                    "fecha": pedido["fecha"],
                    "monto": pedido["monto"],
                    "productos": pedido["productos"],
                }
    return {
        "error": f"No se encontró el pedido {pedido_id}.",
        "pedidos_validos": sorted(
            pedido["pedido_id"]
            for pedidos in PEDIDOS_DB.values()
            for pedido in pedidos
        ),
    }