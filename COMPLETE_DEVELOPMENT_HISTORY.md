# Complete Development History

- `b51f6db`: Removed stray `{% endblock %}` in `templates/staff_login.html`.
- `7343f96`: Redirected already-authenticated staff/admin on `GET /staff-login/`.
- `6b3c6eb`: Added `.select_related("table").prefetch_related("items")` on Kitchen/Waiter queries and safe `table_number` parsing.
- `d6e1b1d`: Added Hotel Room Management, Room Folios, Integrated Billing, Inventory/Recipes, `/expo/reset/` admin lock, and `StaffProfile.is_approved` enforcement (26/26 tests).
- `77c4a6c`: Enforced `@require_POST` on `/expo/reset/` and idempotent inventory deduction (`select_for_update()` + `StockMovement` check).
- `e841b71`: Added Hotel Rooms & Inventory links to `templates/admin_panel.html` and `FINAL_MASTER_DEVELOPMENT_REPORT.md`.
- `bd468c2`: Upgraded login system (email/username login, Remember Me, 5-attempt rate limiting, `/forgot-password/` OTP recovery, `AuditLog`) (29/29 tests).
- `beae412`: Added all Mission 2/3 audit reports and synchronized `main`.
