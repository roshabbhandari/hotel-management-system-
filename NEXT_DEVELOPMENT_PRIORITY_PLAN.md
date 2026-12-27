# Next Development Priority Plan

1. **P0 — Production Infrastructure:** Switch `DATABASES` to PostgreSQL and `CHANNEL_LAYERS` to Redis for Render/cloud scaling; restrict `/expo/reset/` to `ADMIN` or `POST`.
2. **P1 — Hotel Room Management Module:** Build `RoomCategory`, `Room`, `RoomBooking` (with overlap/double-booking prevention), `CheckIn/CheckOut`, and `RoomFolio` (integrating restaurant orders to room bills).
3. **P2 — Inventory & Purchasing:** Add `Ingredient`, `Stock`, `Supplier`, `PurchaseOrder`, and low-stock alerts.
4. **P3 — Nepal-Specific Features:** Add Khalti payment gateway, Bikram Sambat date formatting, and thermal ESC/POS receipt formatting.
