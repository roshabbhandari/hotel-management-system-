# Feature-by-Feature Verification

- **VERIFIED:** Admin/Staff login (email/username, Remember Me, rate limiting, `is_approved`), `/forgot-password/` OTP recovery, `/expo/reset/` (`ADMIN` + `POST`), Receipt IDOR (`403`), Hotel Room Booking + Double-Booking Prevention + Check-in/Check-out, Room Folios + Restaurant-to-Room Transfer, Inventory Purchase + Idempotent Recipe Deduction, Restaurant QR POS + KDS + Waiter Portal + eSewa HMAC.
- **PARTIALLY_IMPLEMENTED:** Visual booking calendar (list view exists, no drag-and-drop calendar), Housekeeping/Maintenance workflows (status field exists on `Room`, no dedicated staff task queue).
- **NOT_IMPLEMENTED:** Khalti payment gateway, Bikram Sambat date formatting, Nepali i18n, Thermal ESC/POS printing, Split bills, Takeaway/Delivery.
