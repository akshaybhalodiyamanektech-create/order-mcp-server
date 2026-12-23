"""Misuse test: send bad calls to the real server and log what comes back.

Run:  python misuse_test.py     (writes logs/misuse_test_log.md, exits 1 if any case fails)
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import anyio
from mcp import StdioServerParameters
from mcp.client import Client
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).parent
LOG = ROOT / "logs" / "misuse_test_log.md"
GET, LIST, CANCEL = "get_order", "list_orders_by_customer", "cancel_order"

CASES = [
    ("Missing field", GET, {}, "INVALID_INPUT"),
    ("Missing field", LIST, {"status": "pending"}, "INVALID_INPUT"),
    ("Missing field (reason)", CANCEL, {"order_id": "ORD-1003"}, "INVALID_INPUT"),
    ("Two missing fields, both reported", CANCEL, {}, "INVALID_INPUT"),
    ("Wrong ID format", GET, {"order_id": "1003"}, "INVALID_INPUT"),
    ("Wrong ID format (lower case)", CANCEL, {"order_id": "ord-1003", "reason": "other"}, "INVALID_INPUT"),
    ("Wrong ID format (name, not ID)", LIST, {"customer_id": "Asha Patel"}, "INVALID_INPUT"),
    ("Wrong ID format (trailing newline)", GET, {"order_id": "ORD-1003\n"}, "INVALID_INPUT"),
    ("Wrong type", GET, {"order_id": 1003}, "INVALID_INPUT"),
    ("Unknown order", GET, {"order_id": "ORD-9999"}, "ORDER_NOT_FOUND"),
    ("Unknown order", CANCEL, {"order_id": "ORD-9999", "reason": "other"}, "ORDER_NOT_FOUND"),
    ("Unknown customer", LIST, {"customer_id": "CUST-999"}, "CUSTOMER_NOT_FOUND"),
    ("Value not in the enum", LIST, {"customer_id": "CUST-001", "status": "open"}, "INVALID_INPUT"),
    ("Number out of range", LIST, {"customer_id": "CUST-001", "limit": 500}, "INVALID_INPUT"),
    ("Unknown parameter", GET, {"order_id": "ORD-1001", "verbose": True}, "INVALID_INPUT"),
    ("Cancel a shipped order", CANCEL, {"order_id": "ORD-1002", "reason": "customer_request"}, "ORDER_NOT_CANCELLABLE"),
    ("Cancel a delivered order", CANCEL, {"order_id": "ORD-1001", "reason": "customer_request"}, "ORDER_NOT_CANCELLABLE"),
    ("Cancel an already cancelled order", CANCEL, {"order_id": "ORD-1005", "reason": "duplicate_order"}, "ORDER_NOT_CANCELLABLE"),
]


async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "server.py")])
    rows, details, passed = [], [], 0
    async with Client(stdio_client(params)) as client:
        server = client.server_info
        for i, (label, tool, args, expected) in enumerate(CASES, 1):
            result = await client.call_tool(tool, args)
            error = (result.structured_content or {}).get("error", {})
            ok = bool(result.is_error) and error.get("code") == expected
            ok = ok and bool(error.get("message") and error.get("how_to_fix"))
            passed += ok
            verdict = "PASS" if ok else "FAIL"
            rows.append(f"| {i} | {label} | `{tool}` | `{json.dumps(args)}` | `{error.get('code')}` | {verdict} |")
            details.append(
                f"### {i}. {label}: {verdict}\n\nInput: `{tool}({json.dumps(args)})`\n\n"
                f"Returned, `isError: {str(bool(result.is_error)).lower()}`:\n\n"
                f"```json\n{result.content[0].text}\n```\n"
            )
        after = [(await client.call_tool(GET, {"order_id": f"ORD-100{n}"})).structured_content["status"] for n in range(1, 6)]
    unchanged = after == ["delivered", "shipped", "pending", "processing", "cancelled"]
    summary = f"{passed} of {len(CASES)} cases passed. Order data unchanged after all cases: {'yes' if unchanged else 'NO'}."
    LOG.parent.mkdir(exist_ok=True)
    LOG.write_text(
        f"# Misuse test log: {server.name} {server.version}\n\n"
        f"Run: {datetime.now().astimezone():%Y-%m-%d %H:%M %Z}, real server over stdio (`python misuse_test.py`)\n\n"
        f"**{summary}**\n\nPASS means: `isError` is true, the code is the expected one, and `message` and "
        "`how_to_fix` (what to do next) are filled in.\n\n"
        "| # | Misuse case | Tool | Input | Error code | Result |\n|---|---|---|---|---|---|\n"
        + "\n".join(rows) + "\n\n## Full errors\n\n" + "\n".join(details)
    )
    print(summary, "Log:", LOG.relative_to(ROOT))
    return passed == len(CASES) and unchanged


if __name__ == "__main__":
    sys.exit(0 if anyio.run(main) else 1)
