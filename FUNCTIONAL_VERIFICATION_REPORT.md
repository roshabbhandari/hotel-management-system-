# Functional Verification Report

- **Command:** `python manage.py check` -> **0 issues (0 silenced)**
- **Command:** `python manage.py test` -> **22 / 22 passed** (95.4s)
- **Verified Workflows:**
  - Customer QR entry, menu browsing, non-empty cart order placement (`test_place_order_non_empty_cart`).
  - Kitchen & Waiter role-based access (`@role_required`).
  - eSewa payment initiation & HMAC signature verification.
  - Email receipt delivery on payment confirmation (`locmem.EmailBackend`).
  - Email OTP send, cooldown (`429`), invalid code (`400`), and verify (`200`).
  - Receipt IDOR protection (`test_order_receipt_idor_blocked` -> `403`).
- **Not Tested / Blocked:** Live Gmail SMTP delivery in production (tested via `locmem.EmailBackend`), live eSewa sandbox/production API, and Hotel/Inventory modules (not implemented).
