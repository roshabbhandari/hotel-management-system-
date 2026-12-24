# Zaika — Expo Presentation & Commercial Guide

## 1. 5-Minute Live Expo Demo Sequence
1. **Landing Page (`/`)**: Introduce Zaika and click **Try Live Expo Demo** (`/expo/reset/`), which resets `zaika-expo` to a clean state and opens `/r/zaika-expo/order/?table=1`.
2. **Customer QR Ordering**: Filter by category/Veg-only, add `Paneer Makhani` to cart, apply promo `ZAIKA10`, and place the order.
3. **Kitchen Display (`/kitchen/`)**: Show the incoming order with live `mm:ss` timer and sound alert; advance `PENDING` → `ACCEPTED` → `PREPARING` → `READY`.
4. **Waiter Dashboard (`/waiter/`)**: Show **Ready to Serve** orders, resolve a waiter call, and confirm payment.
5. **Earnings & Analytics (`/admin-panel/analytics/`)**: Show Today/Week/Month/Year revenue, interactive Chart.js graph, and Best-Selling Items.
6. **Multi-Restaurant Onboarding (`/register-restaurant/`)**: Show how a new restaurant creates its own isolated workspace in 30 seconds.

## 2. Commercial Deployment Requirements
- Set `DJANGO_SECRET_KEY` (50+ random chars), `DJANGO_DEBUG=False`, `SECURE_SSL_REDIRECT=True`, `SMTP_USER`, `SMTP_PASSWORD`, and `ESEWA_SECRET_KEY`.
- Run `python manage.py collectstatic --noinput` and serve via `daphne` (ASGI) behind HTTPS.
