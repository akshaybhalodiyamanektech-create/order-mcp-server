# Misuse test log: order-system 1.1.0

Run: 2026-12-23 17:02 India Standard Time, real server over stdio (`python misuse_test.py`)

**18 of 18 cases passed. Order data unchanged after all cases: yes.**

PASS means: `isError` is true, the code is the expected one, and `message` and `how_to_fix` (what to do next) are filled in.

| # | Misuse case | Tool | Input | Error code | Result |
|---|---|---|---|---|---|
| 1 | Missing field | `get_order` | `{}` | `INVALID_INPUT` | PASS |
| 2 | Missing field | `list_orders_by_customer` | `{"status": "pending"}` | `INVALID_INPUT` | PASS |
| 3 | Missing field (reason) | `cancel_order` | `{"order_id": "ORD-1003"}` | `INVALID_INPUT` | PASS |
| 4 | Two missing fields, both reported | `cancel_order` | `{}` | `INVALID_INPUT` | PASS |
| 5 | Wrong ID format | `get_order` | `{"order_id": "1003"}` | `INVALID_INPUT` | PASS |
| 6 | Wrong ID format (lower case) | `cancel_order` | `{"order_id": "ord-1003", "reason": "other"}` | `INVALID_INPUT` | PASS |
| 7 | Wrong ID format (name, not ID) | `list_orders_by_customer` | `{"customer_id": "Asha Patel"}` | `INVALID_INPUT` | PASS |
| 8 | Wrong ID format (trailing newline) | `get_order` | `{"order_id": "ORD-1003\n"}` | `INVALID_INPUT` | PASS |
| 9 | Wrong type | `get_order` | `{"order_id": 1003}` | `INVALID_INPUT` | PASS |
| 10 | Unknown order | `get_order` | `{"order_id": "ORD-9999"}` | `ORDER_NOT_FOUND` | PASS |
| 11 | Unknown order | `cancel_order` | `{"order_id": "ORD-9999", "reason": "other"}` | `ORDER_NOT_FOUND` | PASS |
| 12 | Unknown customer | `list_orders_by_customer` | `{"customer_id": "CUST-999"}` | `CUSTOMER_NOT_FOUND` | PASS |
| 13 | Value not in the enum | `list_orders_by_customer` | `{"customer_id": "CUST-001", "status": "open"}` | `INVALID_INPUT` | PASS |
| 14 | Number out of range | `list_orders_by_customer` | `{"customer_id": "CUST-001", "limit": 500}` | `INVALID_INPUT` | PASS |
| 15 | Unknown parameter | `get_order` | `{"order_id": "ORD-1001", "verbose": true}` | `INVALID_INPUT` | PASS |
| 16 | Cancel a shipped order | `cancel_order` | `{"order_id": "ORD-1002", "reason": "customer_request"}` | `ORDER_NOT_CANCELLABLE` | PASS |
| 17 | Cancel a delivered order | `cancel_order` | `{"order_id": "ORD-1001", "reason": "customer_request"}` | `ORDER_NOT_CANCELLABLE` | PASS |
| 18 | Cancel an already cancelled order | `cancel_order` | `{"order_id": "ORD-1005", "reason": "duplicate_order"}` | `ORDER_NOT_CANCELLABLE` | PASS |

## Full errors

### 1. Missing field: PASS

Input: `get_order({})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "order_id",
    "message": "'order_id' is required",
    "how_to_fix": "Add 'order_id'. Order ID: 'ORD-' followed by 4 digits, e.g. 'ORD-1003'. Then call get_order again.",
    "retryable": true
  }
}
```

### 2. Missing field: PASS

Input: `list_orders_by_customer({"status": "pending"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "customer_id",
    "message": "'customer_id' is required",
    "how_to_fix": "Add 'customer_id'. Customer ID: 'CUST-' followed by 3 digits, e.g. 'CUST-001'. Not the customer's name. Then call list_orders_by_customer again.",
    "retryable": true
  }
}
```

### 3. Missing field (reason): PASS

Input: `cancel_order({"order_id": "ORD-1003"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "reason",
    "message": "'reason' is required",
    "how_to_fix": "Add 'reason'. Why the order is being cancelled. Use 'customer_request' if no reason was given. Then call cancel_order again.",
    "retryable": true
  }
}
```

### 4. Two missing fields, both reported: PASS

Input: `cancel_order({})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": [
      "order_id",
      "reason"
    ],
    "message": "'order_id' is required; 'reason' is required",
    "how_to_fix": "Add 'order_id'. Order ID: 'ORD-' followed by 4 digits, e.g. 'ORD-1003'. Add 'reason'. Why the order is being cancelled. Use 'customer_request' if no reason was given. Then call cancel_order again.",
    "retryable": true
  }
}
```

### 5. Wrong ID format: PASS

Input: `get_order({"order_id": "1003"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "order_id",
    "message": "'order_id' has the wrong format, got \"1003\"",
    "how_to_fix": "Correct 'order_id'. Order ID: 'ORD-' followed by 4 digits, e.g. 'ORD-1003'. Then call get_order again.",
    "retryable": true
  }
}
```

### 6. Wrong ID format (lower case): PASS

Input: `cancel_order({"order_id": "ord-1003", "reason": "other"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "order_id",
    "message": "'order_id' has the wrong format, got \"ord-1003\"",
    "how_to_fix": "Correct 'order_id'. Order ID: 'ORD-' followed by 4 digits, e.g. 'ORD-1003'. Then call cancel_order again.",
    "retryable": true
  }
}
```

### 7. Wrong ID format (name, not ID): PASS

Input: `list_orders_by_customer({"customer_id": "Asha Patel"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "customer_id",
    "message": "'customer_id' has the wrong format, got \"Asha Patel\"",
    "how_to_fix": "Correct 'customer_id'. Customer ID: 'CUST-' followed by 3 digits, e.g. 'CUST-001'. Not the customer's name. Then call list_orders_by_customer again.",
    "retryable": true
  }
}
```

### 8. Wrong ID format (trailing newline): PASS

Input: `get_order({"order_id": "ORD-1003\n"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "order_id",
    "message": "'order_id' has the wrong format, got \"ORD-1003\\n\"",
    "how_to_fix": "Correct 'order_id'. Order ID: 'ORD-' followed by 4 digits, e.g. 'ORD-1003'. Then call get_order again.",
    "retryable": true
  }
}
```

### 9. Wrong type: PASS

Input: `get_order({"order_id": 1003})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "order_id",
    "message": "'order_id' must be of type string, got 1003",
    "how_to_fix": "Correct 'order_id'. Order ID: 'ORD-' followed by 4 digits, e.g. 'ORD-1003'. Then call get_order again.",
    "retryable": true
  }
}
```

### 10. Unknown order: PASS

Input: `get_order({"order_id": "ORD-9999"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "field": "order_id",
    "message": "no order with ID ORD-9999",
    "how_to_fix": "Check the ID with the user, or call list_orders_by_customer to find it.",
    "retryable": true
  }
}
```

### 11. Unknown order: PASS

Input: `cancel_order({"order_id": "ORD-9999", "reason": "other"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "field": "order_id",
    "message": "no order with ID ORD-9999",
    "how_to_fix": "Check the ID with the user, or call list_orders_by_customer to find it.",
    "retryable": true
  }
}
```

### 12. Unknown customer: PASS

Input: `list_orders_by_customer({"customer_id": "CUST-999"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "CUSTOMER_NOT_FOUND",
    "field": "customer_id",
    "message": "no customer with ID CUST-999",
    "how_to_fix": "Ask the user to confirm the customer ID.",
    "retryable": true
  }
}
```

### 13. Value not in the enum: PASS

Input: `list_orders_by_customer({"customer_id": "CUST-001", "status": "open"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "status",
    "message": "'status' must be one of ['pending', 'processing', 'shipped', 'delivered', 'cancelled'], got \"open\"",
    "how_to_fix": "Correct 'status'. Only return orders with this status. Leave out for all orders. Then call list_orders_by_customer again.",
    "retryable": true
  }
}
```

### 14. Number out of range: PASS

Input: `list_orders_by_customer({"customer_id": "CUST-001", "limit": 500})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "limit",
    "message": "'limit' must be at most 20, got 500",
    "how_to_fix": "Correct 'limit'. Maximum orders to return. has_more is true when more matched. Then call list_orders_by_customer again.",
    "retryable": true
  }
}
```

### 15. Unknown parameter: PASS

Input: `get_order({"order_id": "ORD-1001", "verbose": true})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "field": "verbose",
    "message": "unknown parameter 'verbose'",
    "how_to_fix": "Remove it. Allowed parameters: order_id. Then call get_order again.",
    "retryable": true
  }
}
```

### 16. Cancel a shipped order: PASS

Input: `cancel_order({"order_id": "ORD-1002", "reason": "customer_request"})`

Returned, `isError: true`:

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

### 17. Cancel a delivered order: PASS

Input: `cancel_order({"order_id": "ORD-1001", "reason": "customer_request"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "ORDER_NOT_CANCELLABLE",
    "field": "order_id",
    "message": "ORD-1001 is 'delivered'; only pending or processing orders can be cancelled",
    "how_to_fix": "Do not retry. Tell the user it was already delivered and can no longer be cancelled.",
    "retryable": false
  }
}
```

### 18. Cancel an already cancelled order: PASS

Input: `cancel_order({"order_id": "ORD-1005", "reason": "duplicate_order"})`

Returned, `isError: true`:

```json
{
  "error": {
    "code": "ORDER_NOT_CANCELLABLE",
    "field": "order_id",
    "message": "ORD-1005 is 'cancelled'; only pending or processing orders can be cancelled",
    "how_to_fix": "Do not retry. Tell the user it was already cancelled; nothing more is needed.",
    "retryable": false
  }
}
```
