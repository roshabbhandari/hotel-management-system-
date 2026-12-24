import smtplib
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Safely check SMTP configuration and connection without sending emails."

    def handle(self, *args, **options):
        if not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
            self.stdout.write("SMTP_STATUS: NOT CONFIGURED (set SMTP_USER and SMTP_PASSWORD)")
            return
        try:
            with smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=10) as server:
                if settings.EMAIL_USE_TLS:
                    server.starttls()
                server.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
            self.stdout.write("SMTP_STATUS: CONNECTED AND AUTHENTICATED")
        except Exception as exc:
            self.stdout.write(f"SMTP_STATUS: FAILED ({type(exc).__name__})")
