import base64
import hashlib
import hmac
import io
import json
import os
import secrets
import uuid
import qrcode
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from functools import wraps
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMultiAlternatives, send_mail
from datetime import timedelta
from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .models import (
    AuditLog,
    CustomerAccount,
    DemoInquiry,
    EmailOTP,
    Expense,
    FolioCharge,
    FolioPayment,
    Ingredient,
    MenuCategory,
    MenuItem,
    Order,
    OrderItem,
    PaymentTransaction,
    PurchaseOrder,
    RecipeItem,
    Reservation,
    Restaurant,
    RestaurantTable,
    Review,
    Room,
    RoomBooking,
    RoomCategory,
    RoomFolio,
    ServiceRequest,
    StaffProfile,
    StockMovement,
    Supplier,
)


def ensure_seed():
    if Restaurant.objects.exists():
        return
    rest = Restaurant.objects.create(name="Hotel Management System", location="Indore · Dine-In")
    for n in range(1, 7):
        RestaurantTable.objects.create(restaurant=rest, table_number=n)
    cats = {}
    for idx, cname in enumerate(["Starters", "Mains", "Breads", "Drinks"]):
        cats[cname] = MenuCategory.objects.create(restaurant=rest, name=cname, sort_order=idx)
    items = [
        ("Paneer Tikka", "Charred cottage cheese, bell peppers", 260, True, "TANDOOR", "Starters"),
        ("Chicken Tikka", "Smoky clay-oven chicken morsels", 310, False, "TANDOOR", "Starters"),
        ("Paneer Makhani", "Silky tomato gravy, fenugreek", 320, True, "CURRY", "Mains"),
        ("Dal Makhani", "24-hour slow-cooked black lentils", 280, True, "CURRY", "Mains"),
        ("Garlic Naan", "Roasted garlic, cultured butter", 70, True, "TANDOOR", "Breads"),
        ("Mango Lassi", "Chilled, thick Alphonso mango", 120, True, "DRINKS", "Drinks"),
    ]
    for name, desc, price, is_veg, station, cat in items:
        MenuItem.objects.create(
            restaurant=rest,
            category=cats[cat],
            name=name,
            description=desc,
            price=price,
            is_veg=is_veg,
            kitchen_station=station,
        )
    for gname in ("ADMIN", "KITCHEN", "WAITER"):
        Group.objects.get_or_create(name=gname)
    if not User.objects.filter(username="admin").exists():
        User.objects.create_superuser("admin", "admin@hotel.in", "admin123")


def broadcast_event(slug, payload):
    try:
        layer = get_channel_layer()
        if layer:
            async_to_sync(layer.group_send)(
                f"restaurant_{slug}",
                {"type": "restaurant_event", "payload": payload},
            )
    except Exception:
        pass


def get_user_restaurant(user):
    if hasattr(user, "staff_profile"):
        rest = user.staff_profile.restaurant
        if rest.is_suspended:
            raise PermissionDenied("This restaurant account is suspended.")
        return rest
    if user.is_superuser:
        return Restaurant.objects.first()
    raise PermissionDenied("No restaurant assigned to this staff account.")


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            if request.user.is_superuser or request.user.groups.filter(name__in=roles).exists():
                return view_func(request, *args, **kwargs)
            raise PermissionDenied("You do not have permission to access this page.")
        return _wrapped
    return decorator


def landing_view(request):
    ensure_seed()
    if request.method == "POST":
        DemoInquiry.objects.create(
            name=request.POST.get("name", "").strip(),
            restaurant_name=request.POST.get("restaurant_name", "").strip(),
            email=request.POST.get("email", "").strip(),
            phone=request.POST.get("phone", "").strip(),
            message=request.POST.get("message", "").strip(),
        )
        if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD:
            try:
                send_mail(
                    subject=f"New Demo Inquiry: {request.POST.get('restaurant_name', '').strip()}",
                    message=f"From: {request.POST.get('name')} ({request.POST.get('email')})\nPhone: {request.POST.get('phone')}\n\n{request.POST.get('message')}",
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[settings.DEFAULT_FROM_EMAIL],
                    fail_silently=True,
                )
            except Exception:
                pass
        messages.success(request, "Thank you! Your inquiry has been received.")
        return redirect("/")
    return render(request, "landing.html")


def register_restaurant_view(request):
    if request.method == "POST":
        r_name = request.POST.get("restaurant_name", "").strip()
        slug = request.POST.get("slug", "").strip().lower().replace(" ", "-")
        location = request.POST.get("location", "Dine-In").strip()
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        if not r_name or not slug or not username or not password:
            messages.error(request, "All required fields must be filled.")
        elif Restaurant.objects.filter(slug=slug).exists():
            messages.error(request, "Restaurant slug already exists.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken.")
        else:
            rest = Restaurant.objects.create(name=r_name, slug=slug, location=location)
            for n in range(1, 5):
                RestaurantTable.objects.create(restaurant=rest, table_number=n)
            MenuCategory.objects.create(restaurant=rest, name="Mains", sort_order=0)
            user = User.objects.create_user(username=username, email=email, password=password)
            admin_grp, _ = Group.objects.get_or_create(name="ADMIN")
            user.groups.add(admin_grp)
            StaffProfile.objects.create(user=user, restaurant=rest)
            login(request, user)
            messages.success(request, f"{r_name} is ready! Welcome to your Admin Panel.")
            return redirect("/admin-panel/")
    return render(request, "register_restaurant.html")


@role_required("ADMIN")
@require_POST
def expo_reset_view(request):
    demo_rest, _ = Restaurant.objects.get_or_create(
        slug="zaika-expo",
        defaults={"name": "Zaika Expo Demo", "location": "Expo Booth · Live Demo", "is_demo": True},
    )
    demo_rest.is_demo = True
    demo_rest.save()
    Order.objects.filter(restaurant=demo_rest).delete()
    ServiceRequest.objects.filter(restaurant=demo_rest).delete()
    Review.objects.filter(restaurant=demo_rest).delete()
    RestaurantTable.objects.filter(restaurant=demo_rest).delete()
    MenuItem.objects.filter(restaurant=demo_rest).delete()
    MenuCategory.objects.filter(restaurant=demo_rest).delete()

    for n in range(1, 5):
        RestaurantTable.objects.create(restaurant=demo_rest, table_number=n)
    cat_m = MenuCategory.objects.create(restaurant=demo_rest, name="Mains", sort_order=0)
    cat_d = MenuCategory.objects.create(restaurant=demo_rest, name="Drinks", sort_order=1)
    m1 = MenuItem.objects.create(restaurant=demo_rest, category=cat_m, name="Paneer Makhani", description="Silky tomato gravy", price=320, is_veg=True)
    MenuItem.objects.create(restaurant=demo_rest, category=cat_d, name="Mango Lassi", description="Chilled Alphonso mango", price=120, is_veg=True)

    t1 = RestaurantTable.objects.get(restaurant=demo_rest, table_number=1)
    demo_order = Order.objects.create(restaurant=demo_rest, table=t1, status="PENDING", subtotal=320, tax_amount=16, service_charge=16, total_amount=352, customer_name="Expo Guest")
    OrderItem.objects.create(order=demo_order, menu_item=m1, item_name=m1.name, quantity=1, unit_price=m1.price)
    messages.success(request, "Expo Demo environment reset cleanly.")
    return redirect("/r/zaika-expo/order/?table=1")


def qr_entry_view(request, slug, qr_token):
    ensure_seed()
    rest = get_object_or_404(Restaurant, slug=slug)
    table = RestaurantTable.objects.filter(restaurant=rest, qr_token=qr_token).first()
    if not table or not table.is_active:
        messages.error(request, "This QR code is invalid or inactive. Please select your table.")
        return redirect(f"/r/{rest.slug}/order/")
    request.session["verified_table_id"] = table.id
    request.session["verified_restaurant_slug"] = rest.slug
    messages.success(request, f"You're ordering from Table {table.table_number:02d}")
    return redirect(f"/r/{rest.slug}/order/?table={table.table_number}")


def customer_order_view(request, slug=None):
    ensure_seed()
    if slug:
        rest = get_object_or_404(Restaurant, slug=slug)
    else:
        rest = Restaurant.objects.first()

    table_param = request.GET.get("table")
    table = None
    if table_param:
        try:
            table = RestaurantTable.objects.filter(
                restaurant=rest, table_number=int(table_param), is_active=True
            ).first()
        except ValueError:
            table = None
        if not table:
            messages.error(request, "Selected table is unavailable or inactive.")
    elif request.session.get("verified_restaurant_slug") == rest.slug:
        tid = request.session.get("verified_table_id")
        if tid:
            table = RestaurantTable.objects.filter(id=tid, restaurant=rest, is_active=True).first()

    if not table:
        active_tables = RestaurantTable.objects.filter(restaurant=rest, is_active=True).order_by("table_number")
        return render(request, "select_table.html", {"restaurant": rest, "tables": active_tables})

    request.session["verified_table_id"] = table.id
    request.session["verified_restaurant_slug"] = rest.slug

    categories = MenuCategory.objects.filter(restaurant=rest).order_by("sort_order")
    items = MenuItem.objects.filter(restaurant=rest, is_available=True)
    orders = Order.objects.filter(restaurant=rest, table=table).order_by("-created_at")

    customer_email = request.session.get("customer_email")
    customer_name = request.session.get("customer_name")

    return render(
        request,
        "customer_order.html",
        {
            "restaurant": rest,
            "table": table,
            "categories": categories,
            "items": items,
            "orders": orders,
            "customer_email": customer_email,
            "customer_name": customer_name,
        },
    )


@require_POST
def customer_auth_view(request):
    mode = request.POST.get("mode", "register")
    email = request.POST.get("email", "").strip().lower()
    password = request.POST.get("password", "")
    name = request.POST.get("name", "").strip()
    phone = request.POST.get("phone", "").strip()
    table_num = request.POST.get("table_number", "1")

    if mode == "register":
        if CustomerAccount.objects.filter(email=email).exists():
            messages.error(request, "Email already registered. Please sign in.")
        else:
            cust = CustomerAccount.objects.create(
                name=name or "Guest",
                email=email,
                phone=phone,
                password_hash=make_password(password),
            )
            request.session["customer_email"] = cust.email
            request.session["customer_name"] = cust.name
            messages.success(request, f"Welcome, {cust.name}!")
    else:
        cust = CustomerAccount.objects.filter(email=email).first()
        if cust and check_password(password, cust.password_hash):
            request.session["customer_email"] = cust.email
            request.session["customer_name"] = cust.name
            messages.success(request, f"Welcome back, {cust.name}!")
        else:
            messages.error(request, "Invalid email or password.")

    resp = redirect(f"/order/?table={table_num}")
    if request.session.get("customer_email"):
        request.session.set_expiry(60 * 60 * 24 * 365)
        resp.set_cookie("hms_customer_email", request.session["customer_email"], max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
        resp.set_cookie("hms_customer_name", request.session.get("customer_name", "Guest"), max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
    return resp


@require_POST
def place_order_view(request):
    rest = Restaurant.objects.first()
    try:
        table_num = int(request.POST.get("table_number", 1))
    except (TypeError, ValueError):
        table_num = 1
    table = get_object_or_404(RestaurantTable, restaurant=rest, table_number=table_num)
    cart_json = request.POST.get("cart_json", "[]")
    instructions = request.POST.get("special_instructions", "")

    try:
        cart = json.loads(cart_json)
    except Exception:
        cart = []

    if not cart:
        messages.error(request, "Your order is empty.")
        return redirect(f"/order/?table={table_num}")

    subtotal = 0.0
    with transaction.atomic():
        order = Order.objects.create(
            restaurant=rest,
            table=table,
            customer_email=request.session.get("customer_email"),
            customer_name=request.session.get("customer_name", "Guest"),
            special_instructions=instructions,
        )
        for entry in cart:
            mi = MenuItem.objects.filter(id=entry["id"], restaurant=rest).first()
            if mi:
                qty = max(1, int(entry["qty"]))
                subtotal += mi.price * qty
                OrderItem.objects.create(
                    order=order, menu_item=mi, item_name=mi.name, quantity=qty, unit_price=mi.price
                )

        order.subtotal = round(subtotal, 2)
        coupon = request.POST.get("coupon_code", "").strip().upper()
        discount = 0.0
        if coupon == "ZAIKA10":
            discount = round(subtotal * 0.10, 2)
        elif coupon == "WELCOME20":
            discount = round(subtotal * 0.20, 2)
        taxable = max(0.0, subtotal - discount)
        order.tax_amount = round(taxable * rest.tax_rate, 2)
        order.service_charge = round(taxable * rest.service_charge_rate, 2)
        order.total_amount = round(taxable + order.tax_amount + order.service_charge, 2)
        order.save()

    table.status = "OCCUPIED"
    table.save()
    broadcast_event(rest.slug, {"type": "NEW_ORDER", "order_id": order.id, "table": table.table_number})
    messages.success(request, "Your order has been placed! We are preparing it now.")
    resp = redirect(f"/order/?table={table_num}")
    if request.session.get("customer_email"):
        request.session.set_expiry(60 * 60 * 24 * 365)
        resp.set_cookie("hms_customer_email", request.session["customer_email"], max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
        resp.set_cookie("hms_customer_name", request.session.get("customer_name", "Guest"), max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
    return resp


@require_POST
def call_waiter_view(request):
    rest = Restaurant.objects.first()
    try:
        table_num = int(request.POST.get("table_number", 1))
    except (TypeError, ValueError):
        table_num = 1
    req_type = request.POST.get("request_type", "WAITER")
    table = get_object_or_404(RestaurantTable, restaurant=rest, table_number=table_num)
    ServiceRequest.objects.create(restaurant=rest, table=table, request_type=req_type)
    table.status = "WAITER_CALLED"
    table.save()
    broadcast_event(rest.slug, {"type": "SERVICE_REQUEST", "table": table.table_number, "request_type": req_type})
    messages.success(request, "Someone from our team is on the way to your table.")
    resp = redirect(f"/order/?table={table_num}")
    if request.session.get("customer_email"):
        request.session.set_expiry(60 * 60 * 24 * 365)
        resp.set_cookie("hms_customer_email", request.session["customer_email"], max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
        resp.set_cookie("hms_customer_name", request.session.get("customer_name", "Guest"), max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
    return resp


@require_POST
def submit_review_view(request):
    rest = Restaurant.objects.first()
    try:
        table_num = int(request.POST.get("table_number", 1))
    except (TypeError, ValueError):
        table_num = 1
    rating = int(request.POST.get("rating", 5))
    comment = request.POST.get("comment", "").strip()
    if comment:
        Review.objects.create(restaurant=rest, table_number=table_num, rating=rating, comment=comment)
        messages.success(request, "Thank you for sharing your feedback.")
    resp = redirect(f"/order/?table={table_num}")
    if request.session.get("customer_email"):
        request.session.set_expiry(60 * 60 * 24 * 365)
        resp.set_cookie("hms_customer_email", request.session["customer_email"], max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
        resp.set_cookie("hms_customer_name", request.session.get("customer_name", "Guest"), max_age=60 * 60 * 24 * 365, httponly=True, secure=not settings.DEBUG, samesite="Lax")
    return resp


@require_POST
def pay_order_view(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    verified_tid = request.session.get("verified_table_id")
    if verified_tid and order.table_id != verified_tid and not request.user.is_authenticated:
        raise PermissionDenied("You cannot pay for another table's order.")
    method = request.POST.get("method", "ONLINE").upper()
    if method not in ("CASH", "COUNTER", "ONLINE"):
        method = "ONLINE"
    order.payment_method = method
    order.payment_status = "PENDING_VERIFICATION"
    order.save()
    messages.info(request, f"Payment ({method}) initiated. Awaiting confirmation.")
    return redirect(f"/order/?table={order.table.table_number}")


@role_required("ADMIN", "WAITER")
@require_POST
def confirm_payment_view(request, order_id):
    rest = get_user_restaurant(request.user)
    order = get_object_or_404(Order, id=order_id, restaurant=rest)
    order.payment_status = "PAID"
    order.save()
    AuditLog.objects.create(
        restaurant=rest,
        user=request.user,
        action="PAYMENT_CONFIRMED",
        detail=f"Order #{order.id} ({order.payment_method}) ₹{order.total_amount}",
    )

    if order.customer_email:
        cust = CustomerAccount.objects.filter(email=order.customer_email).first()
        if cust:
            cust.loyalty_points += int(order.total_amount // 100)
            cust.save(update_fields=["loyalty_points"])

    if order.customer_email and settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD:
        lines = [
            f"Hi {order.customer_name},",
            f"Thank you for dining at {order.restaurant.name} (Table {order.table.table_number}).",
            f"Order #{order.id} · Payment: {order.payment_method}",
            "----------------------------------------",
        ]
        for oi in order.items.all():
            lines.append(f"{oi.quantity}x {oi.item_name} — ₹{oi.unit_price * oi.quantity:.2f}")
        lines.extend([
            "----------------------------------------",
            f"Subtotal: ₹{order.subtotal:.2f}",
            f"Tax: ₹{order.tax_amount:.2f}",
            f"Service Charge: ₹{order.service_charge:.2f}",
            f"Total Paid: ₹{order.total_amount:.2f}",
        ])
        try:
            msg = EmailMultiAlternatives(
                subject=f"Your {order.restaurant.name} Bill — Order #{order.id}",
                body="\n".join(lines),
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[order.customer_email],
            )
            html_items = "".join(
                f"<tr><td>{oi.quantity}× {oi.item_name}</td><td style='text-align:right'>₹{oi.unit_price * oi.quantity:.2f}</td></tr>"
                for oi in order.items.all()
            )
            msg.attach_alternative(
                f"<h2>{order.restaurant.name} — Order #{order.id}</h2>"
                f"<p>Table {order.table.table_number} · Payment: {order.payment_method}</p>"
                f"<table style='width:100%;max-width:400px'>{html_items}</table>"
                f"<p><strong>Total Paid: ₹{order.total_amount:.2f}</strong></p>",
                "text/html",
            )
            msg.send(fail_silently=False)
        except Exception:
            pass
    return redirect("/waiter/")


def health_view(request):
    return JsonResponse({"status": "ok", "service": "hotel-management-system"})


def ready_view(request):
    from django.db import connection
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ready", "database": "ok"})
    except Exception:
        return JsonResponse({"status": "unavailable", "database": "error"}, status=503)


def manifest_view(request):
    return JsonResponse({
        "name": "Hotel Management System",
        "short_name": "Hotel Management System",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#121110",
        "theme_color": "#E85D2A",
        "icons": [],
    })


def sw_view(request):
    js = """
const CACHE_NAME = 'zaika-offline-v1';
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE_NAME).then((c) => c.addAll(['/offline/'])));
});
self.addEventListener('fetch', (e) => {
  if (e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request).catch(() => caches.match('/offline/')));
  }
});
"""
    return HttpResponse(js.strip(), content_type="application/javascript")


def about_view(request):
    return render(request, "about.html")


def privacy_view(request):
    return render(request, "privacy.html")


def terms_view(request):
    return render(request, "terms.html")


def reserve_table_view(request, slug):
    rest = get_object_or_404(Restaurant, slug=slug)
    if request.method == "POST":
        res_obj = Reservation.objects.create(
            restaurant=rest,
            guest_name=request.POST.get("guest_name", "").strip(),
            guest_email=request.POST.get("guest_email", "").strip(),
            party_size=max(1, int(request.POST.get("party_size", 2))),
            reserved_for=request.POST.get("reserved_for", "").strip(),
        )
        if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD and res_obj.guest_email:
            try:
                send_mail(
                    subject=f"Reservation Received — {rest.name}",
                    message=f"Hi {res_obj.guest_name},\n\nWe received your table reservation for {res_obj.party_size} guests at {res_obj.reserved_for}.\n\nThank you,\n{rest.name}",
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[res_obj.guest_email],
                    fail_silently=True,
                )
            except Exception:
                pass
        messages.success(request, "Reservation request submitted!")
        return redirect(f"/r/{rest.slug}/reserve/")
    return render(request, "reserve.html", {"restaurant": rest})


@role_required("ADMIN")
def admin_expenses_view(request):
    rest = get_user_restaurant(request.user)
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        try:
            amt = float(request.POST.get("amount", 0))
        except ValueError:
            amt = 0.0
        if title and amt > 0:
            Expense.objects.create(restaurant=rest, title=title, amount=amt)
            messages.success(request, "Expense recorded.")
        return redirect("/admin-panel/expenses/")
    expenses = Expense.objects.filter(restaurant=rest).order_by("-created_at")
    total_expenses = round(expenses.aggregate(total=Sum("amount"))["total"] or 0.0, 2)
    return render(request, "admin_expenses.html", {"restaurant": rest, "expenses": expenses, "total_expenses": total_expenses})


ERROR_CATALOG = {
    400: ("Bad Request", "We couldn't understand that request. Please check your input and try again.", True),
    401: ("Sign In Required", "Please sign in to continue.", False),
    403: ("Access Denied", "You don't have permission to view this page.", False),
    404: ("Oops! This page isn't on our menu.", "The page or table you're looking for may have moved or doesn't exist.", False),
    405: ("Method Not Allowed", "That action isn't supported here.", False),
    408: ("Request Timeout", "The connection took too long. Please try again.", True),
    409: ("Conflict", "This action conflicts with the current state. Refresh and try again.", True),
    410: ("Page Expired", "This link or QR code has expired.", False),
    413: ("File Too Large", "The uploaded file exceeds the maximum allowed size.", True),
    415: ("Unsupported File Type", "Please upload a valid image file (PNG, JPG, WebP).", True),
    422: ("Validation Error", "Some fields need your attention before continuing.", True),
    429: ("Too Many Requests", "You're moving a bit fast. Please wait a moment and try again.", True),
    500: ("Something Went Wrong", "Our kitchen hit a small snag. Please try again in a moment.", True),
    502: ("Bad Gateway", "We're having trouble reaching an upstream service.", True),
    503: ("Service Unavailable", "Hotel Management System is temporarily busy. Please try again shortly.", True),
    504: ("Gateway Timeout", "The server took too long to respond. Please retry.", True),
}


def render_error_page(request, status_code):
    title, message, show_retry = ERROR_CATALOG.get(
        status_code, ("Unexpected Error", "An unexpected error occurred.", True)
    )
    if request.path.startswith("/api/") or "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"error": title, "message": message, "status": status_code}, status=status_code)
    return render(
        request,
        "error.html",
        {"status_code": status_code, "title": title, "message": message, "show_retry": show_retry},
        status=status_code,
    )


def error_400(request, exception=None):
    return render_error_page(request, 400)


def error_403(request, exception=None):
    return render_error_page(request, 403)


def error_404(request, exception=None):
    return render_error_page(request, 404)


def error_500(request):
    return render_error_page(request, 500)


def offline_view(request):
    return render(request, "network_error.html")


def network_error_view(request):
    return render(request, "network_error.html")


def esewa_initiate_view(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    if order.payment_status == "PAID":
        messages.info(request, "Order is already paid.")
        return redirect(f"/order/?table={order.table.table_number}")

    tx_uuid = f"ORD-{order.id}-{uuid.uuid4().hex[:8]}"
    PaymentTransaction.objects.create(
        order=order,
        provider="ESEWA",
        transaction_uuid=tx_uuid,
        amount=order.total_amount,
        status="INITIATED",
    )
    secret = os.getenv("ESEWA_SECRET_KEY", "")
    product_code = os.getenv("ESEWA_PRODUCT_CODE", "EPAYTEST")
    total_str = f"{order.total_amount:.2f}"
    msg = f"total_amount={total_str},transaction_uuid={tx_uuid},product_code={product_code}"
    sig = base64.b64encode(
        hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()
    ).decode() if secret else ""

    return JsonResponse({
        "provider": "ESEWA",
        "transaction_uuid": tx_uuid,
        "total_amount": total_str,
        "product_code": product_code,
        "signature_ready": bool(sig),
        "status": "INITIATED",
    })


@require_POST
def esewa_verify_view(request):
    tx_uuid = request.POST.get("transaction_uuid", "")
    tx = PaymentTransaction.objects.filter(transaction_uuid=tx_uuid).first()
    if not tx:
        return JsonResponse({"error": "Transaction not found"}, status=404)
    if tx.status == "VERIFIED":
        return JsonResponse({"error": "Duplicate verification blocked"}, status=400)

    secret = os.getenv("ESEWA_SECRET_KEY", "")
    provided_sig = request.POST.get("signature", "")
    if not secret or not provided_sig:
        tx.status = "FAILED"
        tx.raw_response = "Missing gateway secret or signature"
        tx.save()
        return JsonResponse({"status": "FAILED", "reason": "Gateway credentials not configured"}, status=400)

    expected_msg = f"transaction_uuid={tx.transaction_uuid},total_amount={tx.amount:.2f}"
    expected_sig = base64.b64encode(
        hmac.new(secret.encode(), expected_msg.encode(), hashlib.sha256).digest()
    ).decode()
    if not hmac.compare_digest(provided_sig, expected_sig):
        tx.status = "FAILED"
        tx.raw_response = "Invalid HMAC signature"
        tx.save()
        return JsonResponse({"status": "FAILED", "reason": "Invalid signature"}, status=400)

    tx.status = "VERIFIED"
    tx.save()
    tx.order.payment_status = "PAID"
    tx.order.payment_method = "ESEWA"
    tx.order.save()
    return JsonResponse({"status": "VERIFIED", "order_id": tx.order.id})


def order_receipt_view(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    verified_tid = request.session.get("verified_table_id")
    cust_email = request.session.get("customer_email")
    is_owner = (
        request.user.is_authenticated
        or (verified_tid is not None and order.table_id == verified_tid)
        or (cust_email and order.customer_email and cust_email == order.customer_email)
    )
    if not is_owner:
        raise PermissionDenied("You cannot view another table's receipt.")
    return render(request, "receipt.html", {"order": order})


def staff_login_view(request):
    from django.core.cache import cache
    ensure_seed()
    if request.user.is_authenticated and request.method == "GET":
        return redirect(request.GET.get("next", "/admin-panel/"))
    if request.method == "POST":
        ident = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        ip = request.META.get("REMOTE_ADDR", "unknown")
        rate_key = f"login_fail:{ip}:{ident.lower()}"
        if cache.get(rate_key, 0) >= 5:
            messages.error(request, "Too many failed login attempts. Please wait 15 minutes or reset your password.")
            return render(request, "staff_login.html", status=429)

        lookup_username = ident
        if "@" in ident:
            matched = User.objects.filter(email__iexact=ident).first()
            if matched:
                lookup_username = matched.username

        user = authenticate(request, username=lookup_username, password=password)
        if user:
            profile = getattr(user, "staff_profile", None)
            if not user.is_active:
                messages.error(request, "This account is inactive.")
                return render(request, "staff_login.html", status=403)
            if profile and not profile.is_approved:
                messages.error(request, "Your staff account is pending Admin approval.")
                return render(request, "staff_login.html", status=403)
            if profile and profile.restaurant.is_suspended:
                messages.error(request, "This business account is currently suspended.")
                return render(request, "staff_login.html", status=403)
            cache.delete(rate_key)
            login(request, user)
            if request.POST.get("remember_me") == "1":
                request.session.set_expiry(60 * 60 * 24 * 30)
            else:
                request.session.set_expiry(0)
            AuditLog.objects.create(
                restaurant=profile.restaurant if profile else None,
                user=user,
                action="STAFF_LOGIN",
                detail=f"IP {ip}",
            )
            return redirect(request.GET.get("next", "/admin-panel/"))

        fails = cache.get(rate_key, 0) + 1
        cache.set(rate_key, fails, timeout=900)
        AuditLog.objects.create(action="STAFF_LOGIN_FAILED", detail=f"ident={ident} IP={ip}")
        messages.error(request, "Invalid credentials.")
    return render(request, "staff_login.html")


def forgot_password_view(request):
    if request.method == "POST":
        step = request.POST.get("step", "request")
        email = (request.POST.get("email") or "").strip().lower()
        if step == "request":
            user = User.objects.filter(email__iexact=email).first()
            if user and email:
                EmailOTP.objects.filter(email=email, purpose="password_reset", is_used=False).update(is_used=True)
                code = f"{secrets.randbelow(900000) + 100000}"
                EmailOTP.objects.create(
                    email=email,
                    code=code,
                    purpose="password_reset",
                    expires_at=timezone.now() + timedelta(minutes=10),
                )
                try:
                    send_mail(
                        "Password Recovery Code — Hotel Management System",
                        f"Your 6-digit password recovery code is: {code}\nExpires in 10 minutes.",
                        settings.DEFAULT_FROM_EMAIL,
                        [email],
                        fail_silently=True,
                    )
                except Exception:
                    pass
            messages.success(request, "If an account with that email exists, a 6-digit recovery code has been sent.")
            return render(request, "forgot_password.html", {"step": "verify", "email": email})
        elif step == "reset":
            code = (request.POST.get("code") or "").strip()
            new_pw = request.POST.get("new_password") or ""
            otp = EmailOTP.objects.filter(email=email, purpose="password_reset", is_used=False).order_by("-created_at").first()
            if not otp or not otp.is_valid():
                messages.error(request, "Invalid or expired recovery code.")
                return render(request, "forgot_password.html", {"step": "verify", "email": email})
            if not hmac.compare_digest(otp.code, code):
                otp.attempts += 1
                otp.save(update_fields=["attempts"])
                messages.error(request, "Incorrect recovery code.")
                return render(request, "forgot_password.html", {"step": "verify", "email": email})
            if len(new_pw) < 6:
                messages.error(request, "Password must be at least 6 characters.")
                return render(request, "forgot_password.html", {"step": "verify", "email": email})
            user = User.objects.filter(email__iexact=email).first()
            if user:
                user.set_password(new_pw)
                user.save()
                otp.is_used = True
                otp.save(update_fields=["is_used"])
                AuditLog.objects.create(user=user, action="PASSWORD_RESET", detail=f"Email {email}")
                messages.success(request, "Password updated! Please sign in.")
                return redirect("/staff-login/")
    return render(request, "forgot_password.html", {"step": "request"})


def staff_logout_view(request):
    logout(request)
    return redirect("/staff-login/")


@role_required("KITCHEN", "ADMIN")
def kitchen_view(request):
    ensure_seed()
    rest = get_user_restaurant(request.user)
    orders = (
        Order.objects.filter(restaurant=rest)
        .exclude(status__in=["COMPLETED", "REJECTED"])
        .select_related("table")
        .prefetch_related("items")
        .order_by("-created_at")
    )
    return render(request, "kitchen.html", {"orders": orders, "restaurant": rest})


@role_required("KITCHEN", "ADMIN")
@require_POST
def update_order_status_view(request, order_id):
    rest = get_user_restaurant(request.user)
    order = get_object_or_404(Order, id=order_id, restaurant=rest)
    order.status = request.POST.get("status", order.status)
    order.save()
    if order.status == "COMPLETED":
        with transaction.atomic():
            locked_order = Order.objects.select_for_update().get(id=order.id)
            already_deducted = StockMovement.objects.filter(
                reason="ORDER_CONSUMPTION",
                note__startswith=f"Order #{locked_order.id} ",
            ).exists()
            if not already_deducted:
                for oi in locked_order.items.select_related("menu_item").all():
                    if oi.menu_item:
                        for ri in oi.menu_item.recipe_items.select_related("ingredient").all():
                            deduct = round(ri.quantity_required * oi.quantity, 4)
                            ing = Ingredient.objects.select_for_update().get(id=ri.ingredient_id)
                            ing.stock_qty = round(max(0.0, ing.stock_qty - deduct), 4)
                            ing.save(update_fields=["stock_qty"])
                            StockMovement.objects.create(
                                ingredient=ing,
                                change_qty=-deduct,
                                reason="ORDER_CONSUMPTION",
                                note=f"Order #{locked_order.id} ({oi.quantity}x {oi.item_name})",
                            )
    broadcast_event(order.restaurant.slug, {"type": "ORDER_UPDATED", "order_id": order.id, "status": order.status})
    return redirect("/kitchen/")


@role_required("WAITER", "ADMIN")
def waiter_view(request):
    ensure_seed()
    rest = get_user_restaurant(request.user)
    tables = RestaurantTable.objects.filter(restaurant=rest).order_by("table_number")
    requests_open = ServiceRequest.objects.filter(restaurant=rest, is_resolved=False).order_by("-created_at")
    ready_orders = Order.objects.filter(restaurant=rest, status="READY").order_by("created_at")
    pending_payments = Order.objects.filter(restaurant=rest, payment_status="PENDING_VERIFICATION").order_by("-created_at")
    reviews = Review.objects.filter(restaurant=rest).order_by("-created_at")[:20]
    return render(
        request,
        "waiter.html",
        {
            "tables": tables,
            "service_requests": requests_open,
            "ready_orders": ready_orders,
            "pending_payments": pending_payments,
            "reviews": reviews,
        },
    )


@role_required("WAITER", "ADMIN")
@require_POST
def resolve_request_view(request, req_id):
    rest = get_user_restaurant(request.user)
    req = get_object_or_404(ServiceRequest, id=req_id, restaurant=rest)
    req.is_resolved = True
    req.save()
    req.table.status = "OCCUPIED"
    req.table.save()
    return redirect("/waiter/")


@role_required("ADMIN")
def admin_analytics_view(request):
    ensure_seed()
    rest = get_user_restaurant(request.user)
    now = timezone.localtime(timezone.now())
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_start = today_start - timedelta(days=1)
    week_start = today_start - timedelta(days=today_start.weekday())
    month_start = today_start.replace(day=1)
    year_start = today_start.replace(month=1, day=1)

    paid_orders = Order.objects.filter(
        restaurant=rest, payment_status="PAID"
    ).exclude(status="REJECTED")

    def sum_range(start_dt, end_dt=None):
        qs = paid_orders.filter(created_at__gte=start_dt)
        if end_dt:
            qs = qs.filter(created_at__lt=end_dt)
        return round(qs.aggregate(total=Sum("total_amount"))["total"] or 0.0, 2)

    today_rev = sum_range(today_start)
    yesterday_rev = sum_range(yesterday_start, today_start)
    week_rev = sum_range(week_start)
    month_rev = sum_range(month_start)
    year_rev = sum_range(year_start)

    total_completed = paid_orders.count()
    total_paid_rev = round(paid_orders.aggregate(total=Sum("total_amount"))["total"] or 0.0, 2)
    aov = round(total_paid_rev / total_completed, 2) if total_completed else 0.0

    pending_rev = round(
        Order.objects.filter(
            restaurant=rest, payment_status__in=["UNPAID", "PENDING_VERIFICATION"]
        ).exclude(status="REJECTED").aggregate(total=Sum("total_amount"))["total"] or 0.0,
        2,
    )

    # Range filter
    range_key = request.GET.get("range", "7d")
    start_str = request.GET.get("start", "")
    end_str = request.GET.get("end", "")
    date_error = ""

    if range_key == "today":
        period_start, period_end = today_start, now + timedelta(seconds=1)
        prev_start, prev_end = yesterday_start, today_start
    elif range_key == "30d":
        period_start, period_end = today_start - timedelta(days=29), now + timedelta(seconds=1)
        prev_start, prev_end = period_start - timedelta(days=30), period_start
    elif range_key == "this_month":
        period_start, period_end = month_start, now + timedelta(seconds=1)
        prev_end = month_start
        prev_start = (month_start - timedelta(days=1)).replace(day=1)
    elif range_key == "last_month":
        prev_month_last = month_start - timedelta(days=1)
        period_start = prev_month_last.replace(day=1)
        period_end = month_start
        prev_end = period_start
        prev_start = (period_start - timedelta(days=1)).replace(day=1)
    elif range_key == "this_year":
        period_start, period_end = year_start, now + timedelta(seconds=1)
        prev_start, prev_end = year_start.replace(year=year_start.year - 1), year_start
    elif range_key == "custom" and start_str and end_str:
        try:
            from datetime import datetime
            s_dt = timezone.make_aware(datetime.strptime(start_str, "%Y-%m-%d"))
            e_dt = timezone.make_aware(datetime.strptime(end_str, "%Y-%m-%d")) + timedelta(days=1)
            if s_dt >= e_dt:
                raise ValueError("Start date must be before end date.")
            period_start, period_end = s_dt, e_dt
            span = e_dt - s_dt
            prev_start, prev_end = s_dt - span, s_dt
        except ValueError as exc:
            date_error = str(exc)
            range_key = "7d"
            period_start, period_end = today_start - timedelta(days=6), now + timedelta(seconds=1)
            prev_start, prev_end = period_start - timedelta(days=7), period_start
    else:
        range_key = "7d"
        period_start, period_end = today_start - timedelta(days=6), now + timedelta(seconds=1)
        prev_start, prev_end = period_start - timedelta(days=7), period_start

    period_orders = paid_orders.filter(created_at__gte=period_start, created_at__lt=period_end)
    period_rev = round(period_orders.aggregate(total=Sum("total_amount"))["total"] or 0.0, 2)
    prev_rev = sum_range(prev_start, prev_end)
    pct_change = round(((period_rev - prev_rev) / prev_rev) * 100, 1) if prev_rev > 0 else None

    # Chart series
    chart_labels, chart_values = [], []
    if range_key == "today":
        for h in range(24):
            h_start = today_start + timedelta(hours=h)
            h_end = h_start + timedelta(hours=1)
            chart_labels.append(f"{h:02d}:00")
            chart_values.append(sum_range(h_start, h_end))
    elif range_key == "this_year":
        for m in range(1, 13):
            m_start = year_start.replace(month=m)
            m_end = year_start.replace(month=m + 1) if m < 12 else year_start.replace(year=year_start.year + 1)
            chart_labels.append(m_start.strftime("%b"))
            chart_values.append(sum_range(m_start, m_end))
    else:
        days = max(1, (period_end.date() - period_start.date()).days)
        for d in range(min(days, 60)):
            d_start = period_start + timedelta(days=d)
            d_end = d_start + timedelta(days=1)
            chart_labels.append(d_start.strftime("%d %b"))
            chart_values.append(sum_range(d_start, d_end))

    # Insights from real DB records
    best_items = (
        OrderItem.objects.filter(order__in=paid_orders)
        .values("item_name")
        .annotate(qty=Sum("quantity"))
        .order_by("-qty")[:5]
    )
    payment_breakdown = (
        paid_orders.values("payment_method")
        .annotate(count=Count("id"), total=Sum("total_amount"))
        .order_by("-total")
    )
    status_breakdown = (
        Order.objects.filter(restaurant=rest)
        .values("status")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    return render(
        request,
        "admin_analytics.html",
        {
            "restaurant": rest,
            "today_rev": today_rev,
            "yesterday_rev": yesterday_rev,
            "week_rev": week_rev,
            "month_rev": month_rev,
            "year_rev": year_rev,
            "total_completed": total_completed,
            "aov": aov,
            "pending_rev": pending_rev,
            "range_key": range_key,
            "start_str": start_str,
            "end_str": end_str,
            "date_error": date_error,
            "period_rev": period_rev,
            "prev_rev": prev_rev,
            "pct_change": pct_change,
            "chart_labels_json": json.dumps(chart_labels),
            "chart_values_json": json.dumps(chart_values),
            "best_items": best_items,
            "payment_breakdown": payment_breakdown,
            "status_breakdown": status_breakdown,
        },
    )


@role_required("ADMIN")
def admin_panel_view(request):
    ensure_seed()
    rest = get_user_restaurant(request.user)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_item":
            cat = get_object_or_404(MenuCategory, id=request.POST.get("category_id"))
            MenuItem.objects.create(
                restaurant=rest,
                category=cat,
                name=request.POST.get("name", "").strip(),
                description=request.POST.get("description", "").strip(),
                price=float(request.POST.get("price", 0)),
                is_veg=request.POST.get("is_veg") == "veg",
                kitchen_station=request.POST.get("station", "CURRY"),
                photo=request.FILES.get("photo"),
            )
            messages.success(request, "Dish added to menu.")
        elif action == "delete_item":
            MenuItem.objects.filter(id=request.POST.get("item_id"), restaurant=rest).delete()
            messages.success(request, "Dish removed.")
        elif action == "toggle_stock":
            mi = get_object_or_404(MenuItem, id=request.POST.get("item_id"), restaurant=rest)
            mi.is_available = not mi.is_available
            mi.save()
            messages.success(request, f"{mi.name} marked {'Available' if mi.is_available else 'Sold Out'}.")
        elif action == "update_tables":
            count = max(1, min(50, int(request.POST.get("table_count", 6))))
            for n in range(1, count + 1):
                RestaurantTable.objects.get_or_create(restaurant=rest, table_number=n)
            RestaurantTable.objects.filter(restaurant=rest, table_number__gt=count).delete()
            messages.success(request, f"Updated to {count} tables.")
        return redirect("/admin-panel/")

    orders = Order.objects.filter(restaurant=rest)
    total_sales = sum(o.total_amount for o in orders if o.status != "REJECTED")
    tables = RestaurantTable.objects.filter(restaurant=rest).order_by("table_number")
    qr_list = []
    base_url = request.build_absolute_uri("/order/")
    for t in tables:
        url = f"{base_url}?table={t.table_number}"
        img = qrcode.make(url)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        qr_list.append({"table_number": t.table_number, "url": url, "qr_b64": b64})

    return render(
        request,
        "admin_panel.html",
        {
            "restaurant": rest,
            "total_sales": round(total_sales, 2),
            "total_orders": orders.count(),
            "categories": MenuCategory.objects.filter(restaurant=rest),
            "menu_items": MenuItem.objects.filter(restaurant=rest),
            "qr_list": qr_list,
            "table_count": tables.count(),
        },
    )


@role_required("ADMIN")
@require_POST
def admin_regenerate_qr_view(request, table_id):
    import secrets
    rest = get_user_restaurant(request.user)
    table = get_object_or_404(RestaurantTable, id=table_id, restaurant=rest)
    table.qr_token = secrets.token_urlsafe(16)
    table.save(update_fields=["qr_token"])
    messages.success(request, f"Regenerated QR code for Table {table.table_number}.")
    return redirect("/admin-panel/")


@role_required("ADMIN")
@require_POST
def admin_toggle_table_view(request, table_id):
    rest = get_user_restaurant(request.user)
    table = get_object_or_404(RestaurantTable, id=table_id, restaurant=rest)
    table.is_active = not table.is_active
    table.save(update_fields=["is_active"])
    messages.success(request, f"Table {table.table_number} {'activated' if table.is_active else 'deactivated'}.")
    return redirect("/admin-panel/")


@role_required("ADMIN")
def admin_download_qr_view(request, table_id):
    rest = get_user_restaurant(request.user)
    table = get_object_or_404(RestaurantTable, id=table_id, restaurant=rest)
    url = request.build_absolute_uri(f"/r/{rest.slug}/t/{table.qr_token}/")
    img = qrcode.make(url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    resp = HttpResponse(buf.getvalue(), content_type="image/png")
    resp["Content-Disposition"] = f'attachment; filename="{rest.slug}-table-{table.table_number}.png"'
    return resp


@role_required("ADMIN")
def print_qr_view(request):
    rest = get_user_restaurant(request.user)
    tables = RestaurantTable.objects.filter(restaurant=rest).order_by("table_number")
    base_url = request.build_absolute_uri(f"/r/{rest.slug}/t/")
    qr_list = []
    for t in tables:
        url = f"{base_url}{t.qr_token}/"
        img = qrcode.make(url)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        qr_list.append({
            "id": t.id,
            "table_number": t.table_number,
            "is_active": t.is_active,
            "status": t.status,
            "url": url,
            "qr_b64": b64,
        })
    return render(request, "print_qr.html", {"restaurant": rest, "qr_list": qr_list})


@role_required("ADMIN")
def export_orders_csv(request):
    import csv
    rest = get_user_restaurant(request.user)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{rest.slug}_orders.csv"'
    writer = csv.writer(response)
    writer.writerow(["Order ID", "Table", "Customer", "Status", "Payment", "Total", "Created At"])
    for o in Order.objects.filter(restaurant=rest).order_by("-created_at"):
        writer.writerow([o.id, o.table.table_number, o.customer_email or "Guest", o.status, o.payment_status, o.total_amount, o.created_at])
    return response


def _parse_otp_payload(request):
    if request.content_type and "application/json" in request.content_type:
        try:
            return json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return {}
    return request.POST


@require_POST
def send_otp_view(request):
    """Generate and email a 6-digit OTP to the requested email address."""
    data = _parse_otp_payload(request)
    email = (data.get("email") or "").strip().lower()
    purpose = (data.get("purpose") or "customer_verify").strip()[:32]

    if not email or "@" not in email or "." not in email.split("@")[-1]:
        return JsonResponse({"ok": False, "error": "Please enter a valid email address."}, status=400)

    now = timezone.now()
    recent = EmailOTP.objects.filter(
        email=email,
        purpose=purpose,
        is_used=False,
        created_at__gte=now - timedelta(seconds=30),
    ).exists()
    if recent:
        return JsonResponse(
            {"ok": False, "error": "Please wait 30 seconds before requesting another OTP."},
            status=429,
        )

    EmailOTP.objects.filter(email=email, purpose=purpose, is_used=False).update(is_used=True)
    code = f"{secrets.randbelow(900000) + 100000}"
    EmailOTP.objects.create(
        email=email,
        code=code,
        purpose=purpose,
        expires_at=now + timedelta(minutes=10),
    )

    subject = "Your Hotel Management System Verification Code"
    text_body = (
        f"Your 6-digit verification code is: {code}\n\n"
        "This code will expire in 10 minutes. If you did not request this, please ignore this email."
    )
    html_body = (
        f"<div style='font-family:Inter,Arial,sans-serif;max-width:480px;margin:auto;padding:24px;"
        f"border:1px solid #e5e7eb;border-radius:12px;'>"
        f"<h2 style='margin:0 0 8px;color:#111827;'>Email Verification</h2>"
        f"<p style='color:#4b5563;font-size:14px;'>Use the 6-digit code below to verify your email:</p>"
        f"<div style='font-size:32px;font-weight:700;letter-spacing:6px;color:#2563eb;"
        f"background:#eff6ff;padding:14px 20px;border-radius:8px;text-align:center;margin:16px 0;'>{code}</div>"
        f"<p style='color:#6b7280;font-size:12px;margin:0;'>This code expires in 10 minutes.</p>"
        f"</div>"
    )
    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[email],
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send(fail_silently=False)
    except Exception:
        return JsonResponse(
            {"ok": False, "error": "Unable to send OTP email right now. Please try again."},
            status=500,
        )

    return JsonResponse({"ok": True, "message": f"OTP sent to {email}."})


@require_POST
def verify_otp_view(request):
    """Verify a 6-digit OTP code for the given email address."""
    data = _parse_otp_payload(request)
    email = (data.get("email") or "").strip().lower()
    code = (data.get("code") or "").strip()
    purpose = (data.get("purpose") or "customer_verify").strip()[:32]

    if not email or not code:
        return JsonResponse({"ok": False, "error": "Email and OTP code are required."}, status=400)

    otp = EmailOTP.objects.filter(email=email, purpose=purpose, is_used=False).order_by("-created_at").first()
    if not otp:
        return JsonResponse({"ok": False, "error": "No active OTP found. Please request a new code."}, status=400)

    if otp.attempts >= 5:
        return JsonResponse({"ok": False, "error": "Too many failed attempts. Please request a new OTP."}, status=429)

    if timezone.now() > otp.expires_at:
        otp.is_used = True
        otp.save(update_fields=["is_used"])
        return JsonResponse({"ok": False, "error": "OTP has expired. Please request a new code."}, status=400)

    if not hmac.compare_digest(otp.code, code):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        remaining = max(0, 5 - otp.attempts)
        return JsonResponse(
            {"ok": False, "error": f"Invalid OTP code. {remaining} attempt(s) remaining."},
            status=400,
        )

    otp.is_used = True
    otp.save(update_fields=["is_used"])
    request.session["otp_verified_email"] = email
    return JsonResponse({"ok": True, "verified": True, "message": "Email verified successfully."})


# --- HOTEL MANAGEMENT, ROOM FOLIOS & INVENTORY ---

@role_required("ADMIN")
def hotel_rooms_view(request):
    from datetime import date
    rest = get_user_restaurant(request.user)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_category":
            RoomCategory.objects.create(
                restaurant=rest,
                name=request.POST.get("name", "Standard").strip(),
                base_price=float(request.POST.get("base_price", 2500)),
                max_guests=int(request.POST.get("max_guests", 2)),
                description=request.POST.get("description", "").strip(),
            )
            messages.success(request, "Room category added.")
        elif action == "add_room":
            cat = get_object_or_404(RoomCategory, id=request.POST.get("category_id"), restaurant=rest)
            Room.objects.create(
                restaurant=rest,
                category=cat,
                room_number=request.POST.get("room_number", "").strip(),
                floor=request.POST.get("floor", "1").strip(),
            )
            messages.success(request, "Room added.")
        elif action == "room_status":
            rm = get_object_or_404(Room, id=request.POST.get("room_id"), restaurant=rest)
            rm.status = request.POST.get("status", rm.status)
            rm.save(update_fields=["status"])
            messages.success(request, f"Room {rm.room_number} marked {rm.status}.")
        elif action == "book_room":
            rm = get_object_or_404(Room, id=request.POST.get("room_id"), restaurant=rest)
            ci = date.fromisoformat(request.POST.get("check_in_date"))
            co = date.fromisoformat(request.POST.get("check_out_date"))
            if co <= ci:
                messages.error(request, "Check-out date must be after check-in date.")
                return redirect("/admin-panel/rooms/")
            with transaction.atomic():
                overlap = RoomBooking.objects.select_for_update().filter(
                    room=rm,
                    status__in=["RESERVED", "CHECKED_IN"],
                    check_in_date__lt=co,
                    check_out_date__gt=ci,
                ).exists()
                if overlap:
                    messages.error(request, f"Room {rm.room_number} is already booked for those dates.")
                    return redirect("/admin-panel/rooms/")
                RoomBooking.objects.create(
                    restaurant=rest,
                    room=rm,
                    guest_name=request.POST.get("guest_name", "").strip() or "Walk-in Guest",
                    guest_email=request.POST.get("guest_email", "").strip(),
                    guest_phone=request.POST.get("guest_phone", "").strip(),
                    check_in_date=ci,
                    check_out_date=co,
                    is_walkin=request.POST.get("is_walkin") == "1",
                )
                messages.success(request, f"Booking created for Room {rm.room_number}.")
        return redirect("/admin-panel/rooms/")

    categories = RoomCategory.objects.filter(restaurant=rest)
    rooms = Room.objects.filter(restaurant=rest).select_related("category").order_by("room_number")
    bookings = RoomBooking.objects.filter(restaurant=rest).select_related("room", "room__category").order_by("-created_at")[:30]
    return render(request, "hotel_rooms.html", {
        "restaurant": rest,
        "categories": categories,
        "rooms": rooms,
        "bookings": bookings,
    })


@role_required("ADMIN")
@require_POST
def hotel_booking_action_view(request, booking_id):
    rest = get_user_restaurant(request.user)
    booking = get_object_or_404(RoomBooking, id=booking_id, restaurant=rest)
    action = request.POST.get("action")
    with transaction.atomic():
        if action == "CHECK_IN" and booking.status == "RESERVED":
            nights = max(1, (booking.check_out_date - booking.check_in_date).days)
            room_total = round(nights * booking.room.category.base_price, 2)
            tax = round(room_total * rest.tax_rate, 2)
            booking.status = "CHECKED_IN"
            booking.save(update_fields=["status"])
            booking.room.status = "OCCUPIED"
            booking.room.save(update_fields=["status"])
            folio, _ = RoomFolio.objects.get_or_create(
                booking=booking,
                defaults={"room_charges": room_total, "tax_amount": tax},
            )
            if not folio.charges.filter(charge_type="ROOM").exists():
                FolioCharge.objects.create(
                    folio=folio,
                    charge_type="ROOM",
                    description=f"Room {booking.room.room_number} ({nights} night(s))",
                    amount=room_total,
                )
            messages.success(request, f"Checked in {booking.guest_name} to Room {booking.room.room_number}.")
        elif action == "CHECK_OUT" and booking.status == "CHECKED_IN":
            folio = getattr(booking, "folio", None)
            if folio and folio.balance_due > 0:
                messages.error(request, f"Cannot check out: ₹{folio.balance_due} balance due.")
                return redirect(f"/admin-panel/folio/{booking.id}/")
            booking.status = "CHECKED_OUT"
            booking.save(update_fields=["status"])
            booking.room.status = "CLEANING"
            booking.room.save(update_fields=["status"])
            if folio:
                folio.status = "SETTLED"
                folio.save(update_fields=["status"])
            messages.success(request, f"Checked out {booking.guest_name}. Room {booking.room.room_number} marked for cleaning.")
        elif action == "CANCEL" and booking.status == "RESERVED":
            booking.status = "CANCELLED"
            booking.save(update_fields=["status"])
            messages.success(request, f"Booking #{booking.id} cancelled.")
    return redirect("/admin-panel/rooms/")


@role_required("ADMIN")
def room_folio_view(request, booking_id):
    rest = get_user_restaurant(request.user)
    booking = get_object_or_404(RoomBooking, id=booking_id, restaurant=rest)
    folio, _ = RoomFolio.objects.get_or_create(booking=booking)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_service":
            amt = float(request.POST.get("amount", 0))
            desc = request.POST.get("description", "Room Service").strip()
            if amt > 0:
                with transaction.atomic():
                    FolioCharge.objects.create(folio=folio, charge_type="SERVICE", description=desc, amount=amt)
                    folio.service_charges = round(folio.service_charges + amt, 2)
                    folio.save(update_fields=["service_charges"])
                messages.success(request, f"Added service charge ₹{amt}.")
        elif action == "transfer_order":
            order = get_object_or_404(Order, id=request.POST.get("order_id"), restaurant=rest)
            if booking.status != "CHECKED_IN":
                messages.error(request, "Can only transfer orders to a CHECKED_IN room.")
            elif FolioCharge.objects.filter(order=order).exists():
                messages.error(request, f"Order #{order.id} is already transferred to a folio.")
            else:
                with transaction.atomic():
                    FolioCharge.objects.create(
                        folio=folio,
                        charge_type="RESTAURANT",
                        description=f"Restaurant Order #{order.id}",
                        amount=order.total_amount,
                        order=order,
                    )
                    folio.restaurant_charges = round(folio.restaurant_charges + order.total_amount, 2)
                    folio.save(update_fields=["restaurant_charges"])
                    order.payment_status = "PAID"
                    order.payment_method = f"ROOM_{booking.room.room_number}"
                    order.save(update_fields=["payment_status", "payment_method"])
                messages.success(request, f"Transferred Order #{order.id} (₹{order.total_amount}) to Room {booking.room.room_number}.")
        elif action == "add_payment":
            amt = float(request.POST.get("amount", 0))
            method = request.POST.get("method", "CASH")
            if amt > 0:
                with transaction.atomic():
                    FolioPayment.objects.create(folio=folio, amount=amt, method=method)
                    folio.paid_amount = round(folio.paid_amount + amt, 2)
                    if folio.balance_due <= 0:
                        folio.status = "SETTLED"
                    folio.save(update_fields=["paid_amount", "status"])
                messages.success(request, f"Recorded payment of ₹{amt} ({method}).")
        return redirect(f"/admin-panel/folio/{booking.id}/")

    unpaid_orders = Order.objects.filter(restaurant=rest, payment_status="UNPAID").order_by("-created_at")[:20]
    return render(request, "room_folio.html", {
        "restaurant": rest,
        "booking": booking,
        "folio": folio,
        "charges": folio.charges.all().order_by("-created_at"),
        "payments": folio.payments.all().order_by("-created_at"),
        "unpaid_orders": unpaid_orders,
    })


@role_required("ADMIN")
def inventory_view(request):
    rest = get_user_restaurant(request.user)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_supplier":
            Supplier.objects.create(
                restaurant=rest,
                name=request.POST.get("name", "").strip(),
                phone=request.POST.get("phone", "").strip(),
                email=request.POST.get("email", "").strip(),
            )
            messages.success(request, "Supplier added.")
        elif action == "add_ingredient":
            Ingredient.objects.create(
                restaurant=rest,
                name=request.POST.get("name", "").strip(),
                unit=request.POST.get("unit", "kg").strip(),
                stock_qty=float(request.POST.get("stock_qty", 0)),
                reorder_level=float(request.POST.get("reorder_level", 5)),
                cost_per_unit=float(request.POST.get("cost_per_unit", 0)),
            )
            messages.success(request, "Ingredient added.")
        elif action == "purchase":
            ing = get_object_or_404(Ingredient, id=request.POST.get("ingredient_id"), restaurant=rest)
            sup = Supplier.objects.filter(id=request.POST.get("supplier_id"), restaurant=rest).first()
            qty = float(request.POST.get("quantity", 0))
            cost = float(request.POST.get("total_cost", 0))
            if qty > 0:
                with transaction.atomic():
                    PurchaseOrder.objects.create(restaurant=rest, supplier=sup, ingredient=ing, quantity=qty, total_cost=cost, status="RECEIVED")
                    ing.stock_qty = round(ing.stock_qty + qty, 4)
                    ing.save(update_fields=["stock_qty"])
                    StockMovement.objects.create(ingredient=ing, change_qty=qty, reason="PURCHASE", note=f"PO from {sup.name if sup else 'Direct'}")
                messages.success(request, f"Added {qty} {ing.unit} of {ing.name}.")
        elif action == "adjust":
            ing = get_object_or_404(Ingredient, id=request.POST.get("ingredient_id"), restaurant=rest)
            qty = float(request.POST.get("change_qty", 0))
            reason = request.POST.get("reason", "ADJUSTMENT")
            note = request.POST.get("note", "").strip()
            with transaction.atomic():
                ing.stock_qty = round(max(0.0, ing.stock_qty + qty), 4)
                ing.save(update_fields=["stock_qty"])
                StockMovement.objects.create(ingredient=ing, change_qty=qty, reason=reason, note=note)
            messages.success(request, f"Stock adjusted for {ing.name}.")
        return redirect("/admin-panel/inventory/")

    ingredients = Ingredient.objects.filter(restaurant=rest).order_by("name")
    low_stock = [i for i in ingredients if i.stock_qty <= i.reorder_level]
    suppliers = Supplier.objects.filter(restaurant=rest)
    movements = StockMovement.objects.filter(ingredient__restaurant=rest).select_related("ingredient").order_by("-created_at")[:30]
    return render(request, "inventory.html", {
        "restaurant": rest,
        "ingredients": ingredients,
        "low_stock": low_stock,
        "suppliers": suppliers,
        "movements": movements,
    })
