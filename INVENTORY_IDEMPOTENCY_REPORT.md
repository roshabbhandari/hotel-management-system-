# Inventory Idempotency Report

- **Status:** **VERIFIED**
- **Fix Applied:** `update_order_status_view` (`core/views.py`) locks the order (`select_for_update()`) inside `transaction.atomic()` and checks `StockMovement.objects.filter(reason="ORDER_CONSUMPTION", note__startswith=f"Order #{locked_order.id} ").exists()` before deducting ingredients.
- **Test Evidence:** `test_inventory_purchase_and_order_consumption` completes the same order twice and verifies stock is deducted **exactly once** (`5.0 -> 4.5 kg`).
