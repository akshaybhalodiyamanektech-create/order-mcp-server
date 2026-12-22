"""In-memory sample data. It is rebuilt every time the server starts."""

CUSTOMERS = {
    "CUST-001": "Asha Patel",
    "CUST-002": "Rohan Mehta",
    "CUST-003": "Neha Shah",  # a real customer with no orders yet
}


def _order(order_id, customer_id, order_date, status, items):
    return {
        "order_id": order_id,
        "customer_id": customer_id,
        "customer_name": CUSTOMERS[customer_id],
        "order_date": order_date,
        "status": status,
        "items": [{"name": n, "quantity": q, "unit_price": p} for n, q, p in items],
        "total": sum(q * p for _, q, p in items),
        "currency": "INR",
    }


def sample_orders():
    """Return a fresh copy of the sample orders, keyed by order_id."""
    orders = [
        _order("ORD-1001", "CUST-001", "2026-12-10", "delivered", [("USB-C cable", 2, 350)]),
        _order("ORD-1002", "CUST-001", "2026-12-18", "shipped", [("Wireless mouse", 1, 1200)]),
        _order("ORD-1003", "CUST-001", "2026-12-21", "pending",
               [("Mechanical keyboard", 1, 4500), ("Desk mat", 1, 600)]),
        _order("ORD-1004", "CUST-002", "2026-12-20", "processing", [("Laptop stand", 1, 1800)]),
        _order("ORD-1005", "CUST-002", "2026-12-15", "cancelled", [("Webcam", 1, 2500)]),
    ]
    return {o["order_id"]: o for o in orders}
