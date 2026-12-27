# Room Folio Integrity Report

- **Status:** **VERIFIED**
- **Controls:**
  - Restaurant-to-room transfers require `booking.status == "CHECKED_IN"` and check `FolioCharge.objects.filter(order=order).exists()` to prevent duplicate transfers.
  - Checkout is blocked if `folio.balance_due > 0`.
  - All folio charges and payments execute inside `transaction.atomic()`.
