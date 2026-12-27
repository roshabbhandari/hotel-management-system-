# Performance Verification Report

- **Status:** **VERIFIED**
- **Optimizations:** `kitchen_view` and `waiter_view` use `.select_related("table").prefetch_related("items")` to eliminate N+1 queries; `kitchen.html` and `waiter.html` use WebSockets with 5s polling fallback only when disconnected.
