# Security Hardening Report

- **Status:** **VERIFIED**
- **Fixes:**
  1. `/expo/reset/` (`expo_reset_view`): Restricted to `@role_required("ADMIN")` and `@require_POST` (`GET` returns `405`, unauthenticated redirects to `/staff-login/`).
  2. `StaffProfile.is_approved`: Enforced in `staff_login_view`.
  3. `order_receipt_view`: Enforces table/email/staff ownership (`403` on IDOR).
  4. Hardcoded SMTP password removed from `hotel_site/settings.py`.
