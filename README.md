# Order system MCP server

A small [MCP](https://modelcontextprotocol.io) server in Python with 3 tools for a sample order system. Data is in memory, so it resets each time the server starts. No API key is needed.

| Tool | What it does | Input |
|---|---|---|
| `get_order` | Full details of one order (read-only) | `order_id` |
| `list_orders_by_customer` | A customer's orders, newest first (read-only) | `customer_id`, optional `status`, `limit` |
| `cancel_order` | Cancels a pending or processing order (destructive) | `order_id`, `reason` |

## Run

Needs Python 3.11+ (and Node.js 22.23.4+ for the Inspector).

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first. In Command Prompt use `.venv\Scripts\activate.bat`.

**macOS / Linux**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

**Then, on any system** (use `python` on Windows, `python3` if that is what you have):

```bash
python client_demo.py        # calls every tool from an MCP client
python misuse_test.py        # 18 misuse cases, writes logs/misuse_test_log.md
python -m pytest -q          # 27 tests
npx @modelcontextprotocol/inspector --web python server.py   # MCP Inspector
```

Sample IDs: customers `CUST-001` to `CUST-003`, orders `ORD-1001` to `ORD-1005`.

## Errors

Every failure inside a tool returns a normal tool result with `isError: true`, so the model can read the error and correct itself:

```json
{
  "error": {
    "code": "ORDER_NOT_CANCELLABLE",
    "field": "order_id",
    "message": "ORD-1002 is 'shipped'; only pending or processing orders can be cancelled",
    "how_to_fix": "Do not retry. Tell the user it has already shipped and can no longer be cancelled.",
    "retryable": false
  }
}
```

| Code | When | `retryable` |
|---|---|---|
| `INVALID_INPUT` | missing field, wrong format or type, unknown parameter. All problems are reported at once; `field` is a list if there are several | true |
| `ORDER_NOT_FOUND`, `CUSTOMER_NOT_FOUND` | the ID is well formed but does not exist | true |
| `ORDER_NOT_CANCELLABLE` | the order is shipped, delivered or already cancelled | false |
| `INTERNAL_ERROR` | the server itself failed. Details go to stderr, not to the model | true for reads, false for `cancel_order` |

`how_to_fix` tells the model what to do next. `retryable: true` means calling again can work after doing that.

Every misuse case with its input and returned error: [logs/misuse_test_log.md](logs/misuse_test_log.md)

Two cases are different on purpose:

- A customer with no orders returns an empty list, not an error.
- An unknown tool name is a JSON-RPC protocol error (`-32602`), as the [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) asks.

## Connect to Claude Code

The repo has a project-scoped `.mcp.json`, so there is nothing to add by hand. After creating `.venv` as above, start `claude` from this folder, approve the `order-system` server when asked, and check it with `/mcp`.

The paths in `.mcp.json` are for Linux, macOS and WSL. On native Windows, change the command to `.venv\Scripts\python.exe`.

## Tools being called in the MCP Inspector

Taken on version 1.0.0, so the wording of the two errors is slightly older than what the server returns now.

**get_order**
![get_order](screenshots/01_get_order.png)

**list_orders_by_customer**
![list_orders_by_customer](screenshots/02_list_orders_by_customer.png)

**cancel_order**
![cancel_order](screenshots/03_cancel_order.png)

**Error: wrong ID format**
![bad ID](screenshots/04_error_bad_id.png)

**Error: order already shipped**
![shipped order](screenshots/05_error_shipped_order.png)

Full client output: [logs/client_run.txt](logs/client_run.txt)

## Files

- `server.py`: tool definitions, input checks, handlers
- `data.py`: sample customers and orders
- `.mcp.json`: Claude Code configuration
- `misuse_test.py`: misuse cases and log writer
- `client_demo.py`: MCP client that calls every tool
- `tests/test_server.py`: tests
