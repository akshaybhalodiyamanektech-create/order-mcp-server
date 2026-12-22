"""MCP client: starts server.py over stdio, lists its tools and calls each one.

Run:  python client_demo.py | tee logs/client_run.txt
"""
import json
import sys
from pathlib import Path

import anyio
from mcp import StdioServerParameters
from mcp.client import Client
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import MCPError

SERVER = Path(__file__).with_name("server.py")

CALLS = [
    ("get one order", "get_order", {"order_id": "ORD-1003"}),
    ("list a customer's orders", "list_orders_by_customer", {"customer_id": "CUST-001"}),
    ("customer with no orders (not an error)", "list_orders_by_customer", {"customer_id": "CUST-003"}),
    ("cancel a pending order", "cancel_order", {"order_id": "ORD-1003", "reason": "customer_request"}),
    ("the cancel is visible", "get_order", {"order_id": "ORD-1003"}),
    ("wrong ID format", "get_order", {"order_id": "1003"}),
    ("missing required field", "get_order", {}),
    ("unknown parameter", "get_order", {"order_id": "ORD-1001", "id": 5}),
    ("order does not exist", "get_order", {"order_id": "ORD-9999"}),
    ("status not in the enum", "list_orders_by_customer", {"customer_id": "CUST-001", "status": "open"}),
    ("customer does not exist", "list_orders_by_customer", {"customer_id": "CUST-999"}),
    ("cancel a shipped order", "cancel_order", {"order_id": "ORD-1002", "reason": "wrong_item"}),
    ("cancel the same order twice", "cancel_order", {"order_id": "ORD-1003", "reason": "customer_request"}),
]


async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with Client(stdio_client(params)) as client:
        tools = (await client.list_tools()).tools
        print(f"Connected to {client.server_info.name}, protocol {client.protocol_version}")
        print("Tools:", ", ".join(t.name for t in tools), "\n")
        for i, (label, name, args) in enumerate(CALLS, 1):
            result = await client.call_tool(name, args)
            print(f"--- {i}. {label}\n{name}({json.dumps(args)})  isError={bool(result.is_error)}")
            print(result.content[0].text, "\n")
        print(f"--- {len(CALLS) + 1}. unknown tool name (protocol error, not a tool result)")
        try:
            await client.call_tool("delete_order", {})
        except MCPError as e:
            print("JSON-RPC error:", e)


if __name__ == "__main__":
    anyio.run(main)
