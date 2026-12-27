# Hotel Booking Concurrency Report

- **Status:** **VERIFIED** (Logic & SQLite transaction tests) / **NOT_TESTED** (Live multi-connection PostgreSQL concurrency)
- **Mechanism:** `hotel_rooms_view` uses `transaction.atomic()` + `RoomBooking.objects.select_for_update().filter(room=rm, status__in=["RESERVED", "CHECKED_IN"], check_in_date__lt=co, check_out_date__gt=ci).exists()`.
- **Test Evidence:** `test_hotel_booking_folio_and_integrated_checkout` confirms overlapping bookings are rejected.
