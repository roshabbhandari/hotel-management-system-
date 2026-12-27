# Real-World E2E Verification

- **Status:** **VERIFIED** (`26 / 26` automated tests passing; `manage.py check`: 0 issues)
- **Verified Journeys:**
  - **Hotel:** RoomCategory + Room -> Booking -> Double-booking blocked -> Check-in -> Folio -> Payment -> Check-out (`test_hotel_booking_folio_and_integrated_checkout`).
  - **Restaurant:** Table -> Order -> Kitchen -> Completion -> Inventory deduction -> Receipt (`test_place_order_non_empty_cart`, `test_inventory_purchase_and_order_consumption`).
  - **Integrated:** Hotel guest -> Restaurant order -> Room folio transfer -> Combined checkout.
  - **Staff:** Pending staff blocked from login (`test_staff_approval_enforced_on_login`).
