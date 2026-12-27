# Security Status Audit

## Resolved Findings
1. **[CRITICAL -> FIXED]** Hardcoded SMTP App Password removed from `hotel_site/settings.py` (`os.getenv('SMTP_PASSWORD', '')`).
2. **[HIGH -> FIXED]** IDOR in `order_receipt_view` (`core/views.py`) fixed; unauthenticated users without matching table/email session receive `403 Forbidden`.
3. **[MEDIUM -> FIXED]** `HttpOnly` and `Secure` (when `DEBUG=False`) flags added to `hms_customer_email` and `hms_customer_name` cookies.
4. **[LOW -> FIXED]** `https://*.onrender.com` added to `CSRF_TRUSTED_ORIGINS`.

## Remaining Risks
1. **[MEDIUM]** `expo_reset_view` (`/expo/reset/` in `core/views.py`) is unauthenticated `GET` and resets `zaika-expo` demo data. Should be restricted to `POST` or `DEBUG=True` / `ADMIN` in production.
2. **[LOW]** `StaffProfile.is_approved` exists in `core/models.py`, but `staff_login_view` currently uses standard Django `authenticate()` without checking `is_approved` (removed when OTP was temporarily disabled).
