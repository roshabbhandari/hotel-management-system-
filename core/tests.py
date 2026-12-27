import json
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from core.models import AuditLog, DemoInquiry, Expense, MenuItem, Order, PaymentTransaction, Reservation, Restaurant, RestaurantTable, Review, ServiceRequest, StaffProfile
from core.views import ensure_seed
from hotel_site.asgi import application


@override_settings(SECURE_SSL_REDIRECT=False)
class HotelPlatformTests(TestCase):
    def setUp(self):
        ensure_seed()
        self.rest = Restaurant.objects.first()
        self.table = RestaurantTable.objects.filter(restaurant=self.rest, table_number=1).first()
        self.item = MenuItem.objects.filter(restaurant=self.rest).first()

        self.admin_user = User.objects.get(username="admin")
        self.kitchen_user = User.objects.create_user("chef", "chef@hotel.in", "chef123")
        self.kitchen_user.groups.add(Group.objects.get(name="KITCHEN"))
        StaffProfile.objects.create(user=self.kitchen_user, restaurant=self.rest)

        self.waiter_user = User.objects.create_user("aman", "aman@hotel.in", "aman123")
        self.waiter_user.groups.add(Group.objects.get(name="WAITER"))
        StaffProfile.objects.create(user=self.waiter_user, restaurant=self.rest)

    def test_customer_order_page_loads_with_categories(self):
        res = self.client.get("/order/?table=1")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Table 1")
        self.assertContains(res, "Starters")

    def test_customer_registration_and_login(self):
        res = self.client.post(
            "/customer-auth/",
            {"mode": "register", "name": "Riya", "email": "riya@example.com", "password": "secret123", "table_number": "1"},
        )
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.client.session["customer_email"], "riya@example.com")

    def test_place_order_with_coupon_and_payment_verification(self):
        cart = json.dumps([{"id": self.item.id, "qty": 2}])
        res = self.client.post(
            "/place-order/",
            {"table_number": "1", "cart_json": cart, "coupon_code": "ZAIKA10"},
        )
        self.assertEqual(res.status_code, 302)
        order = Order.objects.first()
        self.assertIsNotNone(order)
        expected_subtotal = round(self.item.price * 2, 2)
        self.assertEqual(order.subtotal, expected_subtotal)
        self.assertLess(order.total_amount, expected_subtotal * 1.10)  # 10% coupon applied

        # Customer initiates payment -> must NOT become PAID immediately
        self.client.post(f"/pay-order/{order.id}/", {"method": "ONLINE"})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "PENDING_VERIFICATION")

        # Waiter confirms payment -> becomes PAID
        self.client.force_login(self.waiter_user)
        self.client.post(f"/confirm-payment/{order.id}/")
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "PAID")

    def test_rbac_enforcement(self):
        # Kitchen user cannot access Admin Panel
        self.client.force_login(self.kitchen_user)
        self.assertEqual(self.client.get("/admin-panel/").status_code, 403)
        self.assertEqual(self.client.get("/kitchen/").status_code, 200)

        # Waiter user cannot access Kitchen or Admin
        self.client.force_login(self.waiter_user)
        self.assertEqual(self.client.get("/admin-panel/").status_code, 403)
        self.assertEqual(self.client.get("/kitchen/").status_code, 403)
        self.assertEqual(self.client.get("/waiter/").status_code, 200)

        # Admin user can access Admin Panel
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get("/admin-panel/").status_code, 200)

    def test_waiter_call_review_and_ready_orders(self):
        self.client.post("/call-waiter/", {"table_number": "1", "request_type": "WATER"})
        self.assertEqual(ServiceRequest.objects.filter(is_resolved=False).count(), 1)

        self.client.post("/submit-review/", {"table_number": "1", "rating": "5", "comment": "Great food!"})
        self.assertEqual(Review.objects.count(), 1)

        order = Order.objects.create(restaurant=self.rest, table=self.table, status="READY", total_amount=100)
        self.client.force_login(self.waiter_user)
        res = self.client.get("/waiter/")
        self.assertContains(res, f"Order #{order.id}")

    def test_health_endpoint(self):
        res = self.client.get("/health/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

    def test_multi_restaurant_slug_isolation(self):
        other = Restaurant.objects.create(name="Himalayan Kitchen", slug="himalayan-ktm", location="Kathmandu")
        RestaurantTable.objects.create(restaurant=other, table_number=1)
        res = self.client.get("/r/himalayan-ktm/order/?table=1")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Himalayan Kitchen")
        self.assertNotContains(res, "Paneer Tikka")

    def test_esewa_initiate_and_reject_unverified(self):
        order = Order.objects.create(restaurant=self.rest, table=self.table, total_amount=500.0)
        res = self.client.get(f"/payment/esewa/initiate/{order.id}/")
        self.assertEqual(res.status_code, 200)
        tx_uuid = res.json()["transaction_uuid"]
        self.assertEqual(PaymentTransaction.objects.filter(transaction_uuid=tx_uuid).count(), 1)

        # Verification without secret/signature must fail
        v_res = self.client.post("/payment/esewa/verify/", {"transaction_uuid": tx_uuid, "signature": "bad"})
        self.assertEqual(v_res.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "UNPAID")

    def test_analytics_dashboard_calculations_and_rbac(self):
        # Non-admin blocked
        self.client.force_login(self.waiter_user)
        self.assertEqual(self.client.get("/admin-panel/analytics/").status_code, 403)

        # Create Paid, Unpaid, and Rejected orders
        Order.objects.create(restaurant=self.rest, table=self.table, status="SERVED", payment_status="PAID", payment_method="ESEWA", total_amount=400.0)
        Order.objects.create(restaurant=self.rest, table=self.table, status="PENDING", payment_status="UNPAID", total_amount=999.0)
        Order.objects.create(restaurant=self.rest, table=self.table, status="REJECTED", payment_status="PAID", total_amount=500.0)

        self.client.force_login(self.admin_user)
        res = self.client.get("/admin-panel/analytics/?range=today")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context["today_rev"], 400.0)
        self.assertEqual(res.context["pending_rev"], 999.0)
        self.assertEqual(res.context["total_completed"], 1)

    def test_cross_restaurant_staff_isolation(self):
        other = Restaurant.objects.create(name="Himalayan Kitchen", slug="himalayan-ktm", location="Kathmandu")
        other_table = RestaurantTable.objects.create(restaurant=other, table_number=1)
        other_order = Order.objects.create(restaurant=other, table=other_table, total_amount=250.0)

        # Waiter from Zaika cannot confirm payment for Himalayan Kitchen
        self.client.force_login(self.waiter_user)
        res = self.client.post(f"/confirm-payment/{other_order.id}/")
        self.assertEqual(res.status_code, 404)

        # Kitchen from Zaika cannot update Himalayan Kitchen's order
        self.client.force_login(self.kitchen_user)
        res = self.client.post(f"/kitchen/order/{other_order.id}/", {"status": "ACCEPTED"})
        self.assertEqual(res.status_code, 404)

    def test_websocket_auth_and_isolation(self):
        async def run_ws():
            # Unauthenticated rejected
            comm = WebsocketCommunicator(application, f"/ws/restaurant/{self.rest.slug}/")
            connected, _ = await comm.connect()
            self.assertFalse(connected)

            # Authenticated staff for same restaurant accepted
            comm2 = WebsocketCommunicator(application, f"/ws/restaurant/{self.rest.slug}/")
            comm2.scope["user"] = self.kitchen_user
            connected2, _ = await comm2.connect()
            self.assertTrue(connected2)
            await comm2.disconnect()

            # Authenticated staff for different restaurant rejected
            comm3 = WebsocketCommunicator(application, "/ws/restaurant/other-slug/")
            comm3.scope["user"] = self.kitchen_user
            connected3, _ = await comm3.connect()
            self.assertFalse(connected3)

        async_to_sync(run_ws)()

    def test_landing_onboarding_and_expo_reset(self):
        # Landing page & inquiry
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.client.post("/", {"name": "Raj", "restaurant_name": "Taj", "email": "raj@taj.in"})
        self.assertEqual(DemoInquiry.objects.count(), 1)

        # Expo reset (requires Admin + POST)
        self.client.force_login(self.admin_user)
        res_expo = self.client.post("/expo/reset/")
        self.assertEqual(res_expo.status_code, 302)
        self.assertTrue(Restaurant.objects.filter(slug="zaika-expo", is_demo=True).exists())

        # Restaurant onboarding
        res_reg = self.client.post("/register-restaurant/", {
            "restaurant_name": "Spice Hub",
            "slug": "spice-hub",
            "location": "Pokhara",
            "username": "spiceadmin",
            "email": "spice@hub.in",
            "password": "password123",
        })
        self.assertEqual(res_reg.status_code, 302)
        self.assertTrue(Restaurant.objects.filter(slug="spice-hub").exists())

    def test_smart_qr_entry_manual_selection_and_regeneration(self):
        # 1. Manual table selection when no table param
        res_sel = self.client.get(f"/r/{self.rest.slug}/order/")
        self.assertEqual(res_sel.status_code, 200)
        self.assertContains(res_sel, "Where are you seated?")

        # 2. Valid QR token opens menu & sets session
        old_token = self.table.qr_token
        res_qr = self.client.get(f"/r/{self.rest.slug}/t/{old_token}/")
        self.assertEqual(res_qr.status_code, 302)
        self.assertEqual(self.client.session["verified_table_id"], self.table.id)

        # 3. Regenerate QR invalidates old token
        self.client.force_login(self.admin_user)
        self.client.post(f"/admin-panel/table/{self.table.id}/regenerate/")
        self.table.refresh_from_db()
        self.assertNotEqual(self.table.qr_token, old_token)

        res_old = self.client.get(f"/r/{self.rest.slug}/t/{old_token}/")
        self.assertEqual(res_old.status_code, 302)
        self.assertIn(f"/r/{self.rest.slug}/order/", res_old.url)

        # 4. Deactivated table rejected
        self.client.post(f"/admin-panel/table/{self.table.id}/toggle/")
        self.table.refresh_from_db()
        self.assertFalse(self.table.is_active)
        res_inactive = self.client.get(f"/r/{self.rest.slug}/t/{self.table.qr_token}/")
        self.assertEqual(res_inactive.status_code, 302)

    def test_pwa_manifest_sw_and_offline(self):
        self.assertEqual(self.client.get("/manifest.json").status_code, 200)
        self.assertEqual(self.client.get("/sw.js").status_code, 200)
        res_off = self.client.get("/offline/")
        self.assertEqual(res_off.status_code, 200)
        self.assertContains(res_off, "Connection Lost")
        res_net = self.client.get("/network-error/")
        self.assertEqual(res_net.status_code, 200)
        self.assertContains(res_net, "Retry Connection")

    def test_info_pages_reservations_and_expenses(self):
        self.assertEqual(self.client.get("/about/").status_code, 200)
        self.assertEqual(self.client.get("/privacy/").status_code, 200)
        self.assertEqual(self.client.get("/terms/").status_code, 200)

        res_r = self.client.post(f"/r/{self.rest.slug}/reserve/", {
            "guest_name": "Kiran",
            "guest_email": "kiran@example.com",
            "party_size": "4",
            "reserved_for": "8:00 PM",
        })
        self.assertEqual(res_r.status_code, 302)
        self.assertEqual(Reservation.objects.count(), 1)

        self.client.force_login(self.admin_user)
        res_e = self.client.post("/admin-panel/expenses/", {"title": "Vegetables", "amount": "1500"})
        self.assertEqual(res_e.status_code, 302)
        self.assertEqual(Expense.objects.count(), 1)

    def test_audit_log_tenant_suspension_and_readiness(self):
        # /ready/ and X-Request-ID
        r = self.client.get("/ready/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("X-Request-ID", r.headers)

        # AuditLog on payment confirmation
        order = Order.objects.create(restaurant=self.rest, table=self.table, total_amount=200.0)
        self.client.force_login(self.waiter_user)
        self.client.post(f"/confirm-payment/{order.id}/")
        self.assertEqual(AuditLog.objects.filter(action="PAYMENT_CONFIRMED").count(), 1)

        # Suspended restaurant blocks staff access
        self.rest.is_suspended = True
        self.rest.save()
        self.assertEqual(self.client.get("/waiter/").status_code, 403)

    def test_custom_error_pages_and_json_errors(self):
        # 404 HTML
        res_404 = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(res_404.status_code, 404)
        self.assertContains(res_404, "Oops! This page isn&#x27;t on our menu.", status_code=404)

        # 404 JSON for API/Accept header
        res_json = self.client.get("/api/nonexistent/", HTTP_ACCEPT="application/json")
        self.assertEqual(res_json.status_code, 404)
        self.assertEqual(res_json.json()["status"], 404)

        # 403 HTML
        self.client.force_login(self.waiter_user)
        res_403 = self.client.get("/admin-panel/")
        self.assertEqual(res_403.status_code, 403)
        self.assertContains(res_403, "Access Denied", status_code=403)

    def test_customer_order_idor_blocked(self):
        table2 = RestaurantTable.objects.filter(restaurant=self.rest, table_number=2).first()
        other_order = Order.objects.create(restaurant=self.rest, table=table2, total_amount=300.0)
        # Set session to Table 1
        self.client.get(f"/r/{self.rest.slug}/t/{self.table.qr_token}/")
        self.assertEqual(self.client.post(f"/pay-order/{other_order.id}/", {"method": "CASH"}).status_code, 403)
        self.assertEqual(self.client.get(f"/order/receipt/{other_order.id}/").status_code, 403)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST_USER="billing@hotel.local",
        EMAIL_HOST_PASSWORD="test-password",
        DEFAULT_FROM_EMAIL="billing@hotel.local",
    )
    def test_bill_email_sent_on_payment_confirmation(self):
        from django.core import mail
        order = Order.objects.create(
            restaurant=self.rest,
            table=self.table,
            customer_email="guest@example.com",
            customer_name="Guest",
            subtotal=200.0,
            tax_amount=10.0,
            service_charge=10.0,
            total_amount=220.0,
            payment_method="CASH",
        )
        self.client.force_login(self.waiter_user)
        self.client.post(f"/confirm-payment/{order.id}/")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["guest@example.com"])
        self.assertIn("Order #", mail.outbox[0].subject)
        self.assertIn("220.00", mail.outbox[0].body)
        self.assertEqual(len(mail.outbox[0].alternatives), 1)

        # Reservation confirmation & Demo inquiry notification emails
        self.client.post(f"/r/{self.rest.slug}/reserve/", {
            "guest_name": "Kiran",
            "guest_email": "kiran@example.com",
            "party_size": "2",
            "reserved_for": "8:00 PM",
        })
        self.client.post("/", {"name": "Raj", "restaurant_name": "Taj", "email": "raj@taj.in"})
        self.assertEqual(len(mail.outbox), 3)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST_USER="billing@hotel.local",
        EMAIL_HOST_PASSWORD="test-password",
    )
    def test_otp_send_and_verify_flow(self):
        from django.core import mail
        from .models import EmailOTP
        # Invalid email
        bad = self.client.post("/api/otp/send/", {"email": "not-an-email"})
        self.assertEqual(bad.status_code, 400)

        # Valid send
        ok = self.client.post("/api/otp/send/", {"email": "staff@hotel.local", "purpose": "staff_verify"})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["ok"])
        self.assertEqual(len(mail.outbox), 1)

        # Cooldown rate limit
        limited = self.client.post("/api/otp/send/", {"email": "staff@hotel.local", "purpose": "staff_verify"})
        self.assertEqual(limited.status_code, 429)

        # Wrong code
        wrong = self.client.post("/api/otp/verify/", {"email": "staff@hotel.local", "code": "000000", "purpose": "staff_verify"})
        self.assertEqual(wrong.status_code, 400)

        # Correct code
        otp = EmailOTP.objects.get(email="staff@hotel.local", is_used=False)
        good = self.client.post("/api/otp/verify/", {"email": "staff@hotel.local", "code": otp.code, "purpose": "staff_verify"})
        self.assertEqual(good.status_code, 200)
        self.assertTrue(good.json()["verified"])

    def test_place_order_non_empty_cart(self):
        import json
        resp = self.client.post("/place-order/", {
            "table_number": str(self.table.table_number),
            "cart_json": json.dumps([{"id": self.item.id, "qty": 2}]),
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Order.objects.filter(table=self.table).count(), 1)

    def test_order_receipt_idor_blocked(self):
        order = Order.objects.create(restaurant=self.rest, table=self.table, subtotal=100, total_amount=100)
        resp = self.client.get(f"/order/receipt/{order.id}/")
        self.assertEqual(resp.status_code, 403)

    def test_expo_reset_requires_admin(self):
        resp = self.client.post("/expo/reset/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/staff-login/", resp["Location"])
        self.client.force_login(self.admin_user)
        get_resp = self.client.get("/expo/reset/")
        self.assertEqual(get_resp.status_code, 405)

    def test_staff_approval_enforced_on_login(self):
        from django.contrib.auth.models import User
        from .models import StaffProfile
        u = User.objects.create_user(username="pending_waiter", password="pw")
        StaffProfile.objects.create(user=u, restaurant=self.rest, is_approved=False)
        resp = self.client.post("/staff-login/", {"username": "pending_waiter", "password": "pw"})
        self.assertEqual(resp.status_code, 403)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_hotel_booking_folio_and_integrated_checkout(self):
        from datetime import date, timedelta
        from .models import FolioCharge, Room, RoomBooking, RoomCategory, RoomFolio
        self.client.force_login(self.admin_user)
        cat = RoomCategory.objects.create(restaurant=self.rest, name="Deluxe", base_price=3000)
        room = Room.objects.create(restaurant=self.rest, category=cat, room_number="201")
        ci = date.today()
        co = ci + timedelta(days=2)

        # Book room
        self.client.post("/admin-panel/rooms/", {
            "action": "book_room",
            "room_id": room.id,
            "guest_name": "Aarav",
            "check_in_date": ci.isoformat(),
            "check_out_date": co.isoformat(),
        })
        self.assertEqual(RoomBooking.objects.filter(room=room).count(), 1)
        booking = RoomBooking.objects.get(room=room)

        # Double-booking same dates must be blocked
        self.client.post("/admin-panel/rooms/", {
            "action": "book_room",
            "room_id": room.id,
            "guest_name": "Duplicate",
            "check_in_date": ci.isoformat(),
            "check_out_date": co.isoformat(),
        })
        self.assertEqual(RoomBooking.objects.filter(room=room).count(), 1)

        # Check in
        self.client.post(f"/admin-panel/bookings/{booking.id}/action/", {"action": "CHECK_IN"})
        booking.refresh_from_db()
        self.assertEqual(booking.status, "CHECKED_IN")

        # Transfer restaurant order to room folio
        order = Order.objects.create(restaurant=self.rest, table=self.table, total_amount=500, payment_status="UNPAID")
        self.client.post(f"/admin-panel/folio/{booking.id}/", {"action": "transfer_order", "order_id": order.id})
        self.assertEqual(FolioCharge.objects.filter(order=order).count(), 1)

        # Pay full balance and check out
        folio = RoomFolio.objects.get(booking=booking)
        self.client.post(f"/admin-panel/folio/{booking.id}/", {"action": "add_payment", "amount": str(folio.balance_due), "method": "CASH"})
        self.client.post(f"/admin-panel/bookings/{booking.id}/action/", {"action": "CHECK_OUT"})
        booking.refresh_from_db()
        self.assertEqual(booking.status, "CHECKED_OUT")

    def test_inventory_purchase_and_order_consumption(self):
        from .models import Ingredient, OrderItem, RecipeItem, StockMovement
        self.client.force_login(self.admin_user)
        ing = Ingredient.objects.create(restaurant=self.rest, name="Paneer", unit="kg", stock_qty=0)
        RecipeItem.objects.create(menu_item=self.item, ingredient=ing, quantity_required=0.25)

        # Purchase 5 kg
        self.client.post("/admin-panel/inventory/", {
            "action": "purchase",
            "ingredient_id": ing.id,
            "quantity": "5",
            "total_cost": "1500",
        })
        ing.refresh_from_db()
        self.assertEqual(ing.stock_qty, 5.0)

        # Complete an order of 2x item -> deducts 0.5 kg
        order = Order.objects.create(restaurant=self.rest, table=self.table, status="READY")
        OrderItem.objects.create(order=order, menu_item=self.item, item_name=self.item.name, quantity=2, unit_price=self.item.price)
        self.client.post(f"/kitchen/order/{order.id}/", {"status": "COMPLETED"})
        # Repeated completion must NOT deduct again (idempotency)
        self.client.post(f"/kitchen/order/{order.id}/", {"status": "COMPLETED"})
        ing.refresh_from_db()
        self.assertEqual(ing.stock_qty, 4.5)
        self.assertEqual(StockMovement.objects.filter(ingredient=ing, reason="ORDER_CONSUMPTION").count(), 1)

    def test_email_login_and_remember_me(self):
        self.admin_user.email = "owner@hotel.local"
        self.admin_user.set_password("pw")
        self.admin_user.save(update_fields=["email", "password"])
        resp = self.client.post("/staff-login/", {
            "username": "owner@hotel.local",
            "password": "pw",
            "remember_me": "1",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertGreater(self.client.session.get_expiry_age(), 86400)

    def test_login_rate_limiting(self):
        from django.core.cache import cache
        cache.clear()
        for _ in range(5):
            r = self.client.post("/staff-login/", {"username": "victim", "password": "wrong"})
            self.assertEqual(r.status_code, 200)
        locked = self.client.post("/staff-login/", {"username": "victim", "password": "wrong"})
        self.assertEqual(locked.status_code, 429)

    def test_forgot_password_recovery_flow(self):
        from .models import EmailOTP
        self.admin_user.email = "recover@hotel.local"
        self.admin_user.save(update_fields=["email"])
        req = self.client.post("/forgot-password/", {"step": "request", "email": "recover@hotel.local"})
        self.assertEqual(req.status_code, 200)
        otp = EmailOTP.objects.get(email="recover@hotel.local", purpose="password_reset", is_used=False)
        reset = self.client.post("/forgot-password/", {
            "step": "reset",
            "email": "recover@hotel.local",
            "code": otp.code,
            "new_password": "new_secure_password",
        })
        self.assertEqual(reset.status_code, 302)
        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.check_password("new_secure_password"))
