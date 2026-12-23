"""Every test talks to the real server over stdio, through an MCP client."""
import sys
from pathlib import Path

import anyio
import pytest
from mcp import StdioServerParameters, types
from mcp.client import Client
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import MCPError

SERVER = Path(__file__).parent.parent / "server.py"


def call(*calls):
    """Run the calls in one fresh server and return their results."""
    async def run():
        params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
        async with Client(stdio_client(params)) as client:
            return [await client.call_tool(name, args) for name, args in calls]

    return anyio.run(run)


def test_lists_three_described_tools():
    async def run():
        params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
        async with Client(stdio_client(params)) as client:
            return (await client.list_tools()).tools

    tools = anyio.run(run)
    assert [t.name for t in tools] == ["get_order", "list_orders_by_customer", "cancel_order"]
    assert all(t.description and t.input_schema["required"] for t in tools)


def test_get_order():
    [r] = call(("get_order", {"order_id": "ORD-1003"}))
    assert not r.is_error
    assert r.structured_content["total"] == 5100


def test_list_newest_first_filter_and_limit():
    everything, shipped, one, none = call(
        ("list_orders_by_customer", {"customer_id": "CUST-001"}),
        ("list_orders_by_customer", {"customer_id": "CUST-001", "status": "shipped"}),
        ("list_orders_by_customer", {"customer_id": "CUST-001", "limit": 1}),
        ("list_orders_by_customer", {"customer_id": "CUST-003"}),
    )
    ids = [o["order_id"] for o in everything.structured_content["orders"]]
    assert ids == ["ORD-1003", "ORD-1002", "ORD-1001"]
    assert [o["order_id"] for o in shipped.structured_content["orders"]] == ["ORD-1002"]
    assert one.structured_content["count"] == 1 and one.structured_content["has_more"]
    assert not none.is_error and none.structured_content["orders"] == []


def test_cancel_changes_the_order_once():
    cancel = ("cancel_order", {"order_id": "ORD-1004", "reason": "customer_request"})
    first, after, second = call(cancel, ("get_order", {"order_id": "ORD-1004"}), cancel)
    assert first.structured_content["previous_status"] == "processing"
    assert after.structured_content["status"] == "cancelled"
    assert second.is_error
    assert second.structured_content["error"]["code"] == "ORDER_NOT_CANCELLABLE"


@pytest.mark.parametrize("name, args, code, field, retryable", [
    ("get_order", {"order_id": "1003"}, "INVALID_INPUT", "order_id", True),
    ("get_order", {"order_id": 1003}, "INVALID_INPUT", "order_id", True),
    ("get_order", {}, "INVALID_INPUT", "order_id", True),
    ("get_order", {"order_id": "ORD-1001", "id": 5}, "INVALID_INPUT", "id", True),
    ("get_order", {"order_id": "ORD-9999"}, "ORDER_NOT_FOUND", "order_id", True),
    ("list_orders_by_customer", {"customer_id": "CUST-001", "status": "open"}, "INVALID_INPUT", "status", True),
    ("list_orders_by_customer", {"customer_id": "CUST-001", "limit": 0}, "INVALID_INPUT", "limit", True),
    ("list_orders_by_customer", {"customer_id": "CUST-001", "limit": 99}, "INVALID_INPUT", "limit", True),
    ("list_orders_by_customer", {"customer_id": "CUST-999"}, "CUSTOMER_NOT_FOUND", "customer_id", True),
    ("cancel_order", {"order_id": "ORD-1003"}, "INVALID_INPUT", "reason", True),
    ("get_order", {"order_id": "ORD-1003\n"}, "INVALID_INPUT", "order_id", True),
    ("get_order", {"order_id": None}, "INVALID_INPUT", "order_id", True),
    ("cancel_order", {}, "INVALID_INPUT", ["order_id", "reason"], True),
    ("cancel_order", {"order_id": "1002", "reason": "bored"}, "INVALID_INPUT", ["order_id", "reason"], True),
    ("cancel_order", {"order_id": "ORD-9999", "reason": "other"}, "ORDER_NOT_FOUND", "order_id", True),
    ("cancel_order", {"order_id": "ORD-1001", "reason": "other"}, "ORDER_NOT_CANCELLABLE", "order_id", False),
    ("cancel_order", {"order_id": "ORD-1002", "reason": "other"}, "ORDER_NOT_CANCELLABLE", "order_id", False),
])
def test_structured_errors(name, args, code, field, retryable):
    [r] = call((name, args))
    error = r.structured_content["error"]
    assert r.is_error
    assert (error["code"], error["field"], error["retryable"]) == (code, field, retryable)
    assert error["message"] and error["how_to_fix"]


def test_unknown_tool_is_a_protocol_error():
    # the client wraps errors raised inside its context in an ExceptionGroup
    with pytest.raises((MCPError, ExceptionGroup)) as caught:
        call(("delete_order", {}))
    text = repr(caught.value)
    assert "Unknown tool: delete_order" in text


def test_whole_number_float_limit_works():
    [r] = call(("list_orders_by_customer", {"customer_id": "CUST-001", "limit": 2.0}))
    assert not r.is_error and r.structured_content["count"] == 2


def test_huge_input_is_not_echoed_back():
    [r] = call(("get_order", {"order_id": "A" * 5000}))
    assert r.is_error and len(r.content[0].text) < 600


def test_a_failed_cancel_changes_nothing():
    _, after = call(
        ("cancel_order", {"order_id": "ORD-1002", "reason": "other"}),
        ("get_order", {"order_id": "ORD-1002"}),
    )
    assert after.structured_content["status"] == "shipped"


@pytest.mark.parametrize("name, args, retryable", [
    ("get_order", {"order_id": "ORD-1001"}, True),
    ("cancel_order", {"order_id": "ORD-1003", "reason": "other"}, False),
])
def test_a_crash_becomes_a_structured_error(monkeypatch, name, args, retryable):
    """In-process, because a crash has to be forced."""
    monkeypatch.syspath_prepend(str(SERVER.parent))
    import server

    def boom(**_):
        raise RuntimeError("db password is hunter2")

    monkeypatch.setitem(server.HANDLERS, name, boom)
    params = types.CallToolRequestParams(name=name, arguments=args)
    r = anyio.run(server.on_call_tool, None, params)
    error = r.structured_content["error"]
    assert r.is_error and (error["code"], error["retryable"]) == ("INTERNAL_ERROR", retryable)
    assert "hunter2" not in r.content[0].text
