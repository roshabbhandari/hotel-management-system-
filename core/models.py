import secrets
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Restaurant(models.Model):
    name = models.CharField(max_length=120, default="Hotel Management System")
    slug = models.SlugField(max_length=80, unique=True, default="zaika-indore")
    location = models.CharField(max_length=120, default="Indore · Dine-In")
    tax_rate = models.FloatField(default=0.05)
    service_charge_rate = models.FloatField(default=0.05)
    is_demo = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class StaffProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_profile")
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="staff_members")
    is_approved = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.username} -> {self.restaurant.slug}"


def generate_qr_token():
    return secrets.token_urlsafe(16)


class RestaurantTable(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="tables")
    table_number = models.PositiveIntegerField()
    name = models.CharField(max_length=60, blank=True, default="")
    qr_token = models.CharField(max_length=48, unique=True, default=generate_qr_token)
    is_active = models.BooleanField(default=True)
    status = models.CharField(max_length=30, default="FREE")  # FREE, OCCUPIED, WAITER_CALLED

    class Meta:
        unique_together = ("restaurant", "table_number")

    def __str__(self):
        return f"Table {self.table_number}"


class MenuCategory(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=80)
    sort_order = models.IntegerField(default=0)

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="menu_items")
    category = models.ForeignKey(MenuCategory, on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    price = models.FloatField()
    is_veg = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True)
    kitchen_station = models.CharField(max_length=40, default="CURRY")
    photo = models.ImageField(upload_to="menu_photos/", blank=True, null=True)

    def __str__(self):
        return f"{self.name} (₹{self.price})"


class CustomerAccount(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30, blank=True, default="")
    password_hash = models.CharField(max_length=255)
    loyalty_points = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.email


class Order(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="orders")
    table = models.ForeignKey(RestaurantTable, on_delete=models.CASCADE, related_name="orders")
    customer_email = models.EmailField(blank=True, null=True)
    customer_name = models.CharField(max_length=120, blank=True, default="Guest")
    status = models.CharField(max_length=30, default="PENDING")
    special_instructions = models.TextField(blank=True, default="")
    subtotal = models.FloatField(default=0.0)
    tax_amount = models.FloatField(default=0.0)
    service_charge = models.FloatField(default=0.0)
    total_amount = models.FloatField(default=0.0)
    payment_status = models.CharField(max_length=30, default="UNPAID")
    payment_method = models.CharField(max_length=30, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.SET_NULL, null=True)
    item_name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.FloatField()


class ServiceRequest(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE)
    table = models.ForeignKey(RestaurantTable, on_delete=models.CASCADE)
    request_type = models.CharField(max_length=40, default="WAITER")
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)


class Review(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE)
    table_number = models.PositiveIntegerField()
    rating = models.PositiveIntegerField(default=5)
    comment = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)


class PaymentTransaction(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="transactions")
    provider = models.CharField(max_length=20, default="ESEWA")  # ESEWA, KHALTI, FONEPAY, CASH
    transaction_uuid = models.CharField(max_length=100, unique=True)
    amount = models.FloatField()
    status = models.CharField(max_length=20, default="INITIATED")  # INITIATED, PENDING, VERIFIED, FAILED
    raw_response = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)


class DemoInquiry(models.Model):
    name = models.CharField(max_length=120)
    restaurant_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True, default="")
    message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)


class Reservation(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="reservations")
    guest_name = models.CharField(max_length=120)
    guest_email = models.EmailField()
    party_size = models.PositiveIntegerField(default=2)
    reserved_for = models.CharField(max_length=60)
    status = models.CharField(max_length=20, default="PENDING")  # PENDING, CONFIRMED, CANCELLED
    created_at = models.DateTimeField(default=timezone.now)


class Expense(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="expenses")
    title = models.CharField(max_length=120)
    amount = models.FloatField()
    created_at = models.DateTimeField(default=timezone.now)


class AuditLog(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, null=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=80)
    detail = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)


class EmailOTP(models.Model):
    email = models.EmailField(db_index=True)
    code = models.CharField(max_length=6)
    purpose = models.CharField(max_length=32, default="customer_verify")
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)

    def is_valid(self):
        return (
            not self.is_used
            and self.attempts < 5
            and timezone.now() <= self.expires_at
        )


# --- HOTEL MANAGEMENT & ROOM FOLIOS ---

class RoomCategory(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="room_categories")
    name = models.CharField(max_length=80)
    base_price = models.FloatField(default=2500.0)
    max_guests = models.PositiveIntegerField(default=2)
    description = models.TextField(blank=True, default="")

    def __str__(self):
        return f"{self.name} (₹{self.base_price})"


class Room(models.Model):
    STATUS_CHOICES = [
        ("AVAILABLE", "Available"),
        ("OCCUPIED", "Occupied"),
        ("CLEANING", "Housekeeping / Cleaning"),
        ("MAINTENANCE", "Maintenance"),
    ]
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="rooms")
    category = models.ForeignKey(RoomCategory, on_delete=models.CASCADE, related_name="rooms")
    room_number = models.CharField(max_length=20)
    floor = models.CharField(max_length=20, blank=True, default="1")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="AVAILABLE")

    class Meta:
        unique_together = ("restaurant", "room_number")

    def __str__(self):
        return f"Room {self.room_number} ({self.category.name})"


class RoomBooking(models.Model):
    STATUS_CHOICES = [
        ("RESERVED", "Reserved"),
        ("CHECKED_IN", "Checked In"),
        ("CHECKED_OUT", "Checked Out"),
        ("CANCELLED", "Cancelled"),
    ]
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="room_bookings")
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="bookings")
    guest_name = models.CharField(max_length=120)
    guest_email = models.EmailField(blank=True, default="")
    guest_phone = models.CharField(max_length=30, blank=True, default="")
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="RESERVED")
    is_walkin = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Booking #{self.id} - Room {self.room.room_number} ({self.guest_name})"


class RoomFolio(models.Model):
    booking = models.OneToOneField(RoomBooking, on_delete=models.CASCADE, related_name="folio")
    room_charges = models.FloatField(default=0.0)
    service_charges = models.FloatField(default=0.0)
    restaurant_charges = models.FloatField(default=0.0)
    tax_amount = models.FloatField(default=0.0)
    paid_amount = models.FloatField(default=0.0)
    status = models.CharField(max_length=20, default="OPEN")  # OPEN, SETTLED
    created_at = models.DateTimeField(default=timezone.now)

    @property
    def total_amount(self):
        return round(self.room_charges + self.service_charges + self.restaurant_charges + self.tax_amount, 2)

    @property
    def balance_due(self):
        return round(max(0.0, self.total_amount - self.paid_amount), 2)


class FolioCharge(models.Model):
    folio = models.ForeignKey(RoomFolio, on_delete=models.CASCADE, related_name="charges")
    charge_type = models.CharField(max_length=20, default="ROOM")  # ROOM, RESTAURANT, SERVICE
    description = models.CharField(max_length=200)
    amount = models.FloatField()
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)


class FolioPayment(models.Model):
    folio = models.ForeignKey(RoomFolio, on_delete=models.CASCADE, related_name="payments")
    amount = models.FloatField()
    method = models.CharField(max_length=20, default="CASH")
    reference = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)


# --- INVENTORY & PURCHASING ---

class Supplier(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="suppliers")
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True, default="")
    email = models.EmailField(blank=True, default="")

    def __str__(self):
        return self.name


class Ingredient(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="ingredients")
    name = models.CharField(max_length=120)
    unit = models.CharField(max_length=20, default="kg")
    stock_qty = models.FloatField(default=0.0)
    reorder_level = models.FloatField(default=5.0)
    cost_per_unit = models.FloatField(default=0.0)

    def __str__(self):
        return f"{self.name} ({self.stock_qty} {self.unit})"


class RecipeItem(models.Model):
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name="recipe_items")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="used_in")
    quantity_required = models.FloatField(default=0.1)


class PurchaseOrder(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="purchase_orders")
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True)
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="purchases")
    quantity = models.FloatField()
    total_cost = models.FloatField(default=0.0)
    status = models.CharField(max_length=20, default="RECEIVED")  # ORDERED, RECEIVED
    created_at = models.DateTimeField(default=timezone.now)


class StockMovement(models.Model):
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="movements")
    change_qty = models.FloatField()
    reason = models.CharField(max_length=30, default="ADJUSTMENT")  # PURCHASE, ORDER_CONSUMPTION, WASTAGE, ADJUSTMENT
    note = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)
