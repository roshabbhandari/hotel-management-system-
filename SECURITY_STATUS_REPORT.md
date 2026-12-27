# Security Status Report

- **Resolved:** Hardcoded SMTP password removed (`settings.py`), Receipt IDOR fixed (`403`), `HttpOnly`/`Secure` cookies added, `/expo/reset/` restricted to `ADMIN` + `POST`, `StaffProfile.is_approved` enforced, 5-attempt login rate limiting added, `AuditLog` tracking enabled.
- **Remaining:** Optional TOTP MFA not implemented.
