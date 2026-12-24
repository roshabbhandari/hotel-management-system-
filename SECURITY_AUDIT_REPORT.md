# Security Audit Report — Hotel Management System

**Date:** 2026-12-24  
**Target:** `C:\Users\rosha\Desktop\Hotel-Management-System` (`https://github.com/roshabbhandari/hotel-management-system-`)  
**Test Suite:** `python manage.py test` — **22 / 22 passed** (`System check identified no issues (0 silenced)`).

---

## 1. Executive Summary
A full-stack security, database, and business-logic audit was performed on the Django + Channels Hotel Management System. Three security vulnerabilities (1 Critical, 1 High, 1 Medium) were identified, patched, and verified with automated regression tests.

---

## 2. Findings & Remediation

### [CRITICAL] Hardcoded SMTP App Password in `hotel_site/settings.py`
- **Affected File:** `hotel_site/settings.py` (`EMAIL_HOST_PASSWORD`)
- **Root Cause:** A Gmail App Password was set as the default fallback in `os.getenv('SMTP_PASSWORD', ...)`, exposing it in source control.
- **Fix:** Removed the hardcoded fallback; `EMAIL_HOST_PASSWORD` now reads strictly from `os.getenv('SMTP_PASSWORD', '')`.
- **Verification:** `manage.py check` and `manage.py test` pass.

### [HIGH] IDOR in `order_receipt_view` (`core/views.py`)
- **Affected Endpoint:** `GET /order/receipt/<order_id>/`
- **Root Cause:** The ownership check `if verified_tid and order.table_id != verified_tid and not request.user.is_authenticated:` allowed any unauthenticated user without a `verified_table_id` session to enumerate and view any order receipt.
- **Fix:** Enforced explicit ownership: access requires `request.user.is_authenticated`, matching `verified_table_id == order.table_id`, or matching `customer_email == order.customer_email`.
- **Retest:** `test_order_receipt_idor_blocked` confirms unauthenticated access returns `403 Forbidden`.

### [MEDIUM] Missing `HttpOnly` / `Secure` Flags on Customer Cookies (`core/views.py`)
- **Affected Function:** `customer_auth_view`
- **Root Cause:** `hms_customer_email` and `hms_customer_name` cookies were set without `httponly=True` or `secure=not settings.DEBUG`.
- **Fix:** Added `httponly=True, secure=not settings.DEBUG, samesite="Lax"`.

---

## 3. Files Modified
- `hotel_site/settings.py`
- `core/views.py`
- `core/tests.py`
- `SECURITY_AUDIT_REPORT.md`

---

## 4. Verification Summary
- `python manage.py check`: **0 issues**
- `python manage.py test`: **22 / 22 passed** (including `test_otp_send_and_verify_flow`, `test_place_order_non_empty_cart`, and `test_order_receipt_idor_blocked`).
