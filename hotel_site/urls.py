from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from core import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('health/', views.health_view, name='health'),
    path('ready/', views.ready_view, name='ready'),
    path('manifest.json', views.manifest_view, name='manifest'),
    path('sw.js', views.sw_view, name='sw'),
    path('offline/', views.offline_view, name='offline'),
    path('network-error/', views.network_error_view, name='network_error'),
    path('', views.landing_view, name='home'),
    path('about/', views.about_view, name='about'),
    path('privacy/', views.privacy_view, name='privacy'),
    path('terms/', views.terms_view, name='terms'),
    path('r/<slug:slug>/reserve/', views.reserve_table_view, name='reserve_table'),
    path('admin-panel/expenses/', views.admin_expenses_view, name='admin_expenses'),
    path('register-restaurant/', views.register_restaurant_view, name='register_restaurant'),
    path('expo/reset/', views.expo_reset_view, name='expo_reset'),
    path('order/', views.customer_order_view, name='customer_order'),
    path('r/<slug:slug>/order/', views.customer_order_view, name='restaurant_order'),
    path('r/<slug:slug>/t/<str:qr_token>/', views.qr_entry_view, name='qr_entry'),
    path('payment/esewa/initiate/<int:order_id>/', views.esewa_initiate_view, name='esewa_initiate'),
    path('payment/esewa/verify/', views.esewa_verify_view, name='esewa_verify'),
    path('customer-auth/', views.customer_auth_view, name='customer_auth'),
    path('api/otp/send/', views.send_otp_view, name='send_otp'),
    path('api/otp/verify/', views.verify_otp_view, name='verify_otp'),
    path('place-order/', views.place_order_view, name='place_order'),
    path('call-waiter/', views.call_waiter_view, name='call_waiter'),
    path('submit-review/', views.submit_review_view, name='submit_review'),
    path('pay-order/<int:order_id>/', views.pay_order_view, name='pay_order'),
    path('confirm-payment/<int:order_id>/', views.confirm_payment_view, name='confirm_payment'),
    path('order/receipt/<int:order_id>/', views.order_receipt_view, name='order_receipt'),
    path('staff-login/', views.staff_login_view, name='staff_login'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('staff-logout/', views.staff_logout_view, name='staff_logout'),
    path('kitchen/', views.kitchen_view, name='kitchen'),
    path('kitchen/order/<int:order_id>/', views.update_order_status_view, name='update_order_status'),
    path('waiter/', views.waiter_view, name='waiter'),
    path('waiter/resolve/<int:req_id>/', views.resolve_request_view, name='resolve_request'),
    path('admin-panel/', views.admin_panel_view, name='admin_panel'),
    path('admin-panel/table/<int:table_id>/regenerate/', views.admin_regenerate_qr_view, name='admin_regenerate_qr'),
    path('admin-panel/table/<int:table_id>/toggle/', views.admin_toggle_table_view, name='admin_toggle_table'),
    path('admin-panel/table/<int:table_id>/qr-download/', views.admin_download_qr_view, name='admin_download_qr'),
    path('admin-panel/analytics/', views.admin_analytics_view, name='admin_analytics'),
    path('admin-panel/print-qr/', views.print_qr_view, name='print_qr'),
    path('admin-panel/export-csv/', views.export_orders_csv, name='export_orders_csv'),
    path('admin-panel/rooms/', views.hotel_rooms_view, name='hotel_rooms'),
    path('admin-panel/bookings/<int:booking_id>/action/', views.hotel_booking_action_view, name='hotel_booking_action'),
    path('admin-panel/folio/<int:booking_id>/', views.room_folio_view, name='room_folio'),
    path('admin-panel/inventory/', views.inventory_view, name='inventory'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler400 = 'core.views.error_400'
handler403 = 'core.views.error_403'
handler404 = 'core.views.error_404'
handler500 = 'core.views.error_500'
