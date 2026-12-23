"""Order system MCP server (stdio) with 3 tools.

    get_order                 read one order
    list_orders_by_customer   read a customer's orders
    cancel_order              change an order (destructive)

Every failure inside a tool comes back as a tool result with isError = true and
a structured error the model can act on: code, field, message, how_to_fix and
retryable. That includes unexpected crashes (INTERNAL_ERROR). Only an unknown
tool name is a JSON-RPC protocol error, as the MCP specification asks.
"""
import json
import logging

import anyio
from jsonschema import Draft202012Validator
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from mcp.shared.exceptions import MCPError

from data import CUSTOMERS, sample_orders

ORDERS = sample_orders()
log = logging.getLogger("order-system")

ORDER_ID = {
    "type": "string",
    "pattern": "^ORD-[0-9]{4}$",
    "maxLength": 8,
    "description": "Order ID: 'ORD-' followed by 4 digits, e.g. 'ORD-1003'.",
}
CUSTOMER_ID = {
    "type": "string",
    "pattern": "^CUST-[0-9]{3}$",
    "maxLength": 8,
    "description": "Customer ID: 'CUST-' followed by 3 digits, e.g. 'CUST-001'. Not the customer's name.",
}
# What the model should do next when an order can no longer be cancelled
CANNOT_CANCEL_NEXT = {
    "shipped": "Do not retry. Tell the user it has already shipped and can no longer be cancelled.",
    "delivered": "Do not retry. Tell the user it was already delivered and can no longer be cancelled.",
    "cancelled": "Do not retry. Tell the user it was already cancelled; nothing more is needed.",
}
STATUSES = ["pending", "processing", "shipped", "delivered", "cancelled"]
CANCELLABLE = ["pending", "processing"]

TOOLS = [
    types.Tool(
        name="get_order",
        title="Get order",
        description=(
            "Get the full details of ONE order: customer, date, status, items, total and currency. "
            "Use it when you already know the order ID, for example 'where is ORD-1002?'. "
            "If you only know the customer, call list_orders_by_customer first. Read-only."
        ),
        input_schema={
            "type": "object",
            "properties": {"order_id": ORDER_ID},
            "required": ["order_id"],
            "additionalProperties": False,
        },
        annotations=types.ToolAnnotations(read_only_hint=True, open_world_hint=False),
    ),
    types.Tool(
        name="list_orders_by_customer",
        title="List orders by customer",
        description=(
            "List a customer's orders, newest first, as short summaries (order_id, order_date, "
            "status, total, currency). Use it when you know the customer ID but not the order ID, "
            "or to filter one customer's orders by status. Summaries have no items: call get_order "
            "for those. An empty list is not an error, it means no orders matched. Read-only."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "customer_id": CUSTOMER_ID,
                "status": {
                    "type": "string",
                    "enum": STATUSES,
                    "description": "Only return orders with this status. Leave out for all orders.",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20,
                    "default": 10,
                    "description": "Maximum orders to return. has_more is true when more matched.",
                },
            },
            "required": ["customer_id"],
            "additionalProperties": False,
        },
        annotations=types.ToolAnnotations(read_only_hint=True, open_world_hint=False),
    ),
    types.Tool(
        name="cancel_order",
        title="Cancel order",
        description=(
            "Cancel ONE order. This changes data and cannot be undone, so call it only when the user "
            "has clearly asked to cancel that specific order. Only 'pending' and 'processing' orders "
            "can be cancelled; shipped, delivered or already cancelled orders return an error. "
            "Returns the order ID, the previous status and the new status."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "order_id": ORDER_ID,
                "reason": {
                    "type": "string",
                    "enum": ["customer_request", "duplicate_order", "wrong_item", "other"],
                    "description": "Why the order is being cancelled. Use 'customer_request' if no reason was given.",
                },
            },
            "required": ["order_id", "reason"],
            "additionalProperties": False,
        },
        annotations=types.ToolAnnotations(
            read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
        ),
    ),
]
VALIDATORS = {t.name: Draft202012Validator(t.input_schema) for t in TOOLS}


class OrderToolError(Exception):
    """An expected failure that is reported to the model as a structured error."""

    def __init__(self, code, field, message, how_to_fix, retryable):
        super().__init__(message)
        self.payload = {
            "code": code,
            "field": field,
            "message": message,
            "how_to_fix": how_to_fix,
            # true = calling again can work, after doing what how_to_fix says
            "retryable": retryable,
        }


def short(value, limit=60):
    """The rejected value as JSON, cut so a huge input is not echoed back in full."""
    text = json.dumps(value)
    return text if len(text) <= limit else text[:limit] + "..."


def describe(name, error, args):
    """Turn one schema violation into (field, message, how_to_fix) entries."""
    properties = VALIDATORS[name].schema["properties"]
    rule = error.validator_value
    if error.validator == "required":
        # jsonschema yields one error per missing field, named in its message
        field = next(f for f in rule if error.message.startswith(repr(f)))
        return [(field, f"'{field}' is required", f"Add '{field}'. {properties[field]['description']}")]
    if error.validator == "additionalProperties":
        fix = f"Remove it. Allowed parameters: {', '.join(properties)}."
        return [(f, f"unknown parameter '{short(f)[1:-1]}'", fix) for f in args if f not in properties]
    field, got = error.path[0], short(error.instance)
    message = {
        "type": f"'{field}' must be of type {rule}, got {got}",
        "pattern": f"'{field}' has the wrong format, got {got}",
        "maxLength": f"'{field}' has the wrong format, got {got}",
        "enum": f"'{field}' must be one of {rule}, got {got}",
        "minimum": f"'{field}' must be at least {rule}, got {got}",
        "maximum": f"'{field}' must be at most {rule}, got {got}",
    }[error.validator]
    return [(field, message, f"Correct '{field}'. {error.schema['description']}")]


def check_input(name, args):
    """Validate arguments against the tool's input schema and report every problem at once."""
    problems = {}
    for error in VALIDATORS[name].iter_errors(args):
        for field, message, fix in describe(name, error, args):
            problems.setdefault(field, (message, fix))
    if not problems:
        return
    raise OrderToolError(
        "INVALID_INPUT",
        next(iter(problems)) if len(problems) == 1 else list(problems),
        "; ".join(message for message, _ in problems.values()),
        " ".join(fix for _, fix in problems.values()) + f" Then call {name} again.",
        True,
    )


def find_order(order_id):
    if order_id not in ORDERS:
        raise OrderToolError(
            "ORDER_NOT_FOUND", "order_id", f"no order with ID {order_id}",
            "Check the ID with the user, or call list_orders_by_customer to find it.", True,
        )
    return ORDERS[order_id]


def get_order(order_id):
    return find_order(order_id)


def list_orders_by_customer(customer_id, status=None, limit=10):
    if customer_id not in CUSTOMERS:
        raise OrderToolError(
            "CUSTOMER_NOT_FOUND", "customer_id", f"no customer with ID {customer_id}",
            "Ask the user to confirm the customer ID.", True,
        )
    limit = int(limit)
    matches = [
        o for o in ORDERS.values()
        if o["customer_id"] == customer_id and status in (None, o["status"])
    ]
    matches.sort(key=lambda o: o["order_date"], reverse=True)
    fields = ("order_id", "order_date", "status", "total", "currency")
    return {
        "customer_id": customer_id,
        "orders": [{f: o[f] for f in fields} for o in matches[:limit]],
        "count": len(matches[:limit]),
        "has_more": len(matches) > limit,
    }


def cancel_order(order_id, reason):
    order = find_order(order_id)
    previous = order["status"]
    if previous not in CANCELLABLE:
        raise OrderToolError(
            "ORDER_NOT_CANCELLABLE", "order_id",
            f"{order_id} is '{previous}'; only {' or '.join(CANCELLABLE)} orders can be cancelled",
            CANNOT_CANCEL_NEXT[previous], False,
        )
    order["status"] = "cancelled"
    order["cancel_reason"] = reason
    return {"order_id": order_id, "previous_status": previous, "status": "cancelled", "reason": reason}


HANDLERS = {
    "get_order": get_order,
    "list_orders_by_customer": list_orders_by_customer,
    "cancel_order": cancel_order,
}


RETRY_ONCE = "Call it once more with the same input. If it fails again, tell the user the order system is unavailable."
NEXT_AFTER_CRASH = {
    "get_order": RETRY_ONCE,
    "list_orders_by_customer": RETRY_ONCE,
    "cancel_order": "Do not call cancel_order again yet. Call get_order to see whether the order was cancelled.",
}


def to_result(payload, is_error=False):
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(payload, indent=2))],
        structured_content=payload,
        is_error=is_error,
    )


async def on_list_tools(ctx, params):
    return types.ListToolsResult(tools=TOOLS)


async def on_call_tool(ctx, params):
    if params.name not in HANDLERS:
        raise MCPError(types.INVALID_PARAMS, f"Unknown tool: {params.name}")
    args = params.arguments or {}
    try:
        check_input(params.name, args)
        return to_result(HANDLERS[params.name](**args))
    except OrderToolError as e:
        return to_result({"error": e.payload}, is_error=True)
    except Exception:
        log.exception("%s failed", params.name)
        crash = OrderToolError(
            "INTERNAL_ERROR", None, f"{params.name} failed because of a server problem, not your input",
            NEXT_AFTER_CRASH[params.name], params.name != "cancel_order",
        )
        return to_result({"error": crash.payload}, is_error=True)


server = Server(
    "order-system",
    version="1.1.0",
    instructions="Look up and cancel orders in a sample order system.",
    on_list_tools=on_list_tools,
    on_call_tool=on_call_tool,
)


async def main():
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    anyio.run(main)
