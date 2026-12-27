# Feature-by-Feature Status

## Hotel Management
- Room management: **NOT IMPLEMENTED**
- Room categories & availability: **NOT IMPLEMENTED**
- Reservations & booking calendar: **PARTIALLY IMPLEMENTED** (`Reservation` model + `/r/<slug>/reserve/` for restaurant tables, not hotel rooms)
- Double-booking prevention: **NOT IMPLEMENTED**
- Guest management: **PARTIALLY IMPLEMENTED** (`CustomerAccount` model)
- Check-in & checkout: **NOT IMPLEMENTED**
- Housekeeping / Maintenance / Room folios: **NOT IMPLEMENTED**

## Restaurant Management
- Table management & QR codes: **VERIFIED** (`RestaurantTable`, `/admin-panel/print-qr/`, `/admin-panel/table/<id>/regenerate/`)
- Interactive floor plan: **NOT IMPLEMENTED**
- Menu management: **VERIFIED** (`MenuCategory`, `MenuItem`, `/admin-panel/`)
- Food modifiers & add-ons: **NOT IMPLEMENTED** (removed from UI on user request)
- Restaurant POS (Dine-in): **VERIFIED** (`/order/`, `/place-order/`, floating cart + bill preview)
- Takeaway & delivery: **NOT IMPLEMENTED**
- Kitchen display & order tracking: **VERIFIED** (`/kitchen/`, WebSockets + 5s polling fallback, stopped timer on `SERVED`)
- Waiter portal & sound alerts: **VERIFIED** (`/waiter/`, `WAITER_CALL` WebSocket + `playWaiterChime()`)
- Split bills: **NOT IMPLEMENTED**
- Discounts: **VERIFIED** (`ZAIKA10`, `WELCOME20` in `place_order_view`)
- Receipts & payments: **VERIFIED** (`/order/receipt/<id>/`, `/pay-order/<id>/`, `/confirm-payment/<id>/`)

## Integrated Hotel & Restaurant / Inventory
- Room-charge transfers / Combined checkout / Combined invoices: **NOT IMPLEMENTED**
- Stock, Ingredients, Suppliers, Purchase Orders, Recipes, Wastage: **NOT IMPLEMENTED**

## Owner Dashboard & Staff
- Revenue analytics, Expenses, CSV export: **VERIFIED** (`/admin-panel/analytics/`, `/admin-panel/expenses/`, `/admin-panel/export-csv/`)
- RBAC roles: **VERIFIED** (`ADMIN`, `KITCHEN`, `WAITER` via `@role_required`)
- Owner, Receptionist, Cashier, Housekeeping, Inventory Manager, Accountant: **NOT IMPLEMENTED**

## Nepal-Specific & Integrations
- NPR / ₹ currency & configurable tax/service charge: **VERIFIED** (`Restaurant.tax_rate`, `service_charge_rate`)
- eSewa HMAC payment: **VERIFIED** (`/payment/esewa/initiate/<id>/`, `/payment/esewa/verify/`)
- Khalti / Nepali language / Bikram Sambat / Thermal printing: **NOT IMPLEMENTED**
- Gmail SMTP (Bills & OTP): **IMPLEMENTED** (`EmailOTP`, `/api/otp/send/`, `/api/otp/verify/`, `confirm_payment_view`)
