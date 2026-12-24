from django.contrib import admin
from .models import (
    Restaurant,
    RestaurantTable,
    MenuCategory,
    MenuItem,
    CustomerAccount,
    Order,
    OrderItem,
    ServiceRequest,
    Review,
)

admin.site.register(Restaurant)
admin.site.register(RestaurantTable)
admin.site.register(MenuCategory)
admin.site.register(MenuItem)
admin.site.register(CustomerAccount)
admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(ServiceRequest)
admin.site.register(Review)
