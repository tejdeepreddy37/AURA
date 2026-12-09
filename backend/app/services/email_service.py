import html
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, Optional, Callable
import logging

from app.core.config import settings
from app.services.email_templates import render_password_reset_otp_email

logger = logging.getLogger(__name__)

class EmailService:
    # Test capture sink for unit and E2E verification
    captured_emails: list = []
    _sender_func: Optional[Callable] = None

    @classmethod
    def set_sender(cls, sender_func: Optional[Callable]) -> None:
        """Inject a custom email sender function for isolated automated testing."""
        cls._sender_func = sender_func

    @classmethod
    def reset_sender(cls) -> None:
        """Reset to standard SMTP delivery."""
        cls._sender_func = None

    @classmethod
    def clear_captured_emails(cls) -> None:
        """Clear test captured emails and reset custom sender."""
        cls.captured_emails.clear()
        cls._sender_func = None

    @staticmethod
    def _is_placeholder_value(val: Optional[str]) -> bool:
        if not val or not val.strip():
            return True
        lowered = val.strip().lower()
        placeholder_markers = (
            "your email provider",
            "smtp hostname",
            "your-smtp",
            "placeholder",
            "changeme",
            "replace-with",
            "replace_with",
        )
        if any(marker in lowered for marker in placeholder_markers):
            return True
        if lowered.startswith("<") and lowered.endswith(">"):
            return True
        return False

    @classmethod
    def is_configured(cls) -> bool:
        """Check if SMTP infrastructure is actively configured with valid, non-placeholder host and sender.
        If authentication is required (e.g. Gmail or SMTP_USERNAME is set), SMTP_PASSWORD must also be present.
        """
        has_host = not cls._is_placeholder_value(settings.SMTP_HOST)
        has_sender = not cls._is_placeholder_value(settings.SMTP_SENDER)
        has_port = bool(settings.SMTP_PORT and settings.SMTP_PORT > 0)
        if not (has_host and has_sender and has_port):
            return False
        if settings.SMTP_USERNAME or "gmail" in settings.SMTP_HOST.lower():
            return not cls._is_placeholder_value(settings.SMTP_PASSWORD) and not cls._is_placeholder_value(settings.SMTP_USERNAME)
        return True

    @classmethod
    def validate_configuration(cls) -> Dict[str, Any]:
        """Inspects and returns system-wide email provider configuration status.
        Guarantees that sensitive secrets (passwords, tokens) are NEVER returned.
        """
        missing_fields = []
        if cls._is_placeholder_value(settings.SMTP_HOST):
            missing_fields.append("SMTP_HOST")
        if cls._is_placeholder_value(settings.SMTP_SENDER):
            missing_fields.append("SMTP_SENDER")
        if not (settings.SMTP_PORT and settings.SMTP_PORT > 0):
            missing_fields.append("SMTP_PORT")
        if "gmail" in (settings.SMTP_HOST or "").lower():
            if cls._is_placeholder_value(settings.SMTP_USERNAME):
                missing_fields.append("SMTP_USERNAME")
            if cls._is_placeholder_value(settings.SMTP_PASSWORD):
                missing_fields.append("SMTP_PASSWORD")
        elif settings.SMTP_USERNAME and cls._is_placeholder_value(settings.SMTP_PASSWORD):
            missing_fields.append("SMTP_PASSWORD")

        configured = len(missing_fields) == 0 and cls.is_configured()

        return {
            "configured": configured,
            "host": settings.SMTP_HOST,
            "port": settings.SMTP_PORT,
            "username_status": "SET" if (settings.SMTP_USERNAME and settings.SMTP_USERNAME.strip()) else "EMPTY",
            "password_status": "SET" if (settings.SMTP_PASSWORD and settings.SMTP_PASSWORD.strip()) else "EMPTY",
            "sender": settings.SMTP_SENDER,
            "use_tls": settings.SMTP_USE_TLS,
            "use_ssl": settings.SMTP_USE_SSL,
            "missing_fields": missing_fields
        }

    @classmethod
    def log_configuration_status(cls) -> None:
        """Logs safe diagnostic info regarding the email provider at startup.
        Never prints secrets or passwords.
        """
        status = cls.validate_configuration()
        if status["configured"]:
            logger.info(
                f"EmailService: Provider configured. Host={status['host']}:{status['port']}, "
                f"Sender={status['sender']}, TLS={status['use_tls']}, SSL={status['use_ssl']}, "
                f"AuthUser={status['username_status']}, AuthPass={status['password_status']}."
            )
        else:
            missing_str = ", ".join(status["missing_fields"]) if status["missing_fields"] else "Incomplete settings"
            logger.warning(
                f"EmailService: Outbound email provider not fully configured (missing: {missing_str}). "
                f"Host={status['host'] or 'EMPTY'}, Port={status['port']}, "
                f"AuthPass={status['password_status']}. Password reset requests will safely fail-closed (HTTP 503)."
            )

    @classmethod
    def send_test_email(cls, to_email: str) -> Dict[str, Any]:
        """Dispatch a system test email through the configured provider to verify visual rendering and connectivity.
        Renders the full Gmail-compatible email template with sample non-secret preview data.
        Contains NO real OTPs, passwords, or secrets.
        """
        subject, text_content, html_content = render_password_reset_otp_email(
            to_email=to_email,
            full_name="AURA Operator",
            otp_code="123456",
            is_test_preview=True
        )
        return cls._send_email_smtp(to_email, subject, text_content, html_content)



    @classmethod
    def _send_email_smtp(cls, to_email: str, subject: str, text_content: str, html_content: str) -> Dict[str, Any]:
        """Attempt to send an email using configured SMTP settings with graceful dev fallback."""
        # Always record in test capture sink for verification
        cls.captured_emails.append({
            "to_email": to_email,
            "subject": subject,
            "text_content": text_content,
            "html_content": html_content,
            "has_password": "password" in text_content.lower() or "password" in html_content.lower()
        })

        # If a test sender is injected, route delivery through it
        if cls._sender_func is not None:
            try:
                return cls._sender_func(
                    to_email=to_email,
                    subject=subject,
                    text_content=text_content,
                    html_content=html_content
                )
            except Exception as e:
                sanitized_err = str(e)
                if settings.SMTP_PASSWORD and settings.SMTP_PASSWORD in sanitized_err:
                    sanitized_err = sanitized_err.replace(settings.SMTP_PASSWORD, "******")
                logger.error(f"EmailService: Injected sender failed for {to_email}: {type(e).__name__} - {sanitized_err}")
                return {
                    "sent": False,
                    "status": "EMAIL_FAILED",
                    "reason": "SENDER_ERROR",
                    "message": f"Failed to send email due to sender error: {sanitized_err}"
                }

        if not cls.is_configured():
            logger.info("EmailService: SMTP not configured. Simulating delivery failure in development mode.")
            return {
                "sent": False,
                "status": "EMAIL_DISABLED",
                "reason": "EMAIL_NOT_CONFIGURED",
                "message": "Email service is not configured in this environment (development mode)."
            }

        sender_addr = settings.SMTP_SENDER.strip() if settings.SMTP_SENDER else "noreply@aura.local"
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        if "<" not in sender_addr:
            msg["From"] = f"AURA AI <{sender_addr}>"
        else:
            msg["From"] = sender_addr
        msg["To"] = to_email

        part1 = MIMEText(text_content, "plain", "utf-8")
        part2 = MIMEText(html_content, "html", "utf-8")
        msg.attach(part1)
        msg.attach(part2)

        timeout = getattr(settings, "SMTP_TIMEOUT_SECONDS", 15)
        use_ssl = getattr(settings, "SMTP_USE_SSL", False) or settings.SMTP_PORT == 465

        try:
            if use_ssl:
                with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=timeout) as server:
                    server.ehlo()
                    if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    server.sendmail(sender_addr, [to_email], msg.as_string())
            else:
                with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=timeout) as server:
                    server.ehlo()
                    if settings.SMTP_USE_TLS:
                        server.starttls()
                        server.ehlo()
                    if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    server.sendmail(sender_addr, [to_email], msg.as_string())
            
            logger.info(f"[SMTP_DISPATCH_SUCCESS] status=EMAIL_SENT host={settings.SMTP_HOST}:{settings.SMTP_PORT}")
            return {
                "sent": True,
                "status": "EMAIL_SENT",
                "reason": "DELIVERED",
                "message": f"Email successfully delivered to {to_email}."
            }
        except Exception as e:
            sanitized_err = str(e)
            if settings.SMTP_PASSWORD and settings.SMTP_PASSWORD in sanitized_err:
                sanitized_err = sanitized_err.replace(settings.SMTP_PASSWORD, "******")
            logger.error(f"[SMTP_DISPATCH_FAILED] category=SMTP_ERROR host={settings.SMTP_HOST}:{settings.SMTP_PORT} err_type={type(e).__name__}")
            return {
                "sent": False,
                "status": "EMAIL_FAILED",
                "reason": "SMTP_ERROR",
                "message": f"Failed to send email due to SMTP error: {sanitized_err}"
            }

    @staticmethod
    def send_welcome_email(
        full_name: str, 
        email: str, 
        username: str, 
        account_type: str = "User"
    ) -> Dict[str, Any]:
        """Generate and dispatch welcome email for newly created accounts."""
        subject = "Welcome to AURA AI — Your Account Has Been Created"
        sign_in_url = f"{settings.FRONTEND_URL}/login"

        text_content = (
            f"Hello {full_name},\n\n"
            f"Welcome to AURA AI (Agentic Unified Reasoning Assistance) — AI Decision Intelligence Platform.\n\n"
            f"Your account has been created successfully with the following details:\n"
            f"• Full Name: {full_name}\n"
            f"• Username: {username}\n"
            f"• Email: {email}\n"
            f"• Account Type: {account_type}\n\n"
            f"You can sign in securely at: {sign_in_url}\n\n"
            f"Best regards,\n"
            f"The AURA AI Team\n"
        )

        html_content = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; color: #1e293b; padding: 24px;">
  <div style="max-width: 560px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden;">
    <div style="background: #0a1024; padding: 24px; text-align: center;">
      <h1 style="color: #ffffff; font-size: 20px; margin: 0; font-weight: 800; letter-spacing: -0.5px;">AURA AI</h1>
      <p style="color: #94a3b8; font-size: 11px; margin: 4px 0 0 0; text-transform: uppercase; letter-spacing: 1px;">Agentic Unified Reasoning Assistance</p>
    </div>
    <div style="padding: 24px;">
      <h2 style="font-size: 16px; font-weight: 700; margin: 0 0 12px 0;">Welcome, {full_name}!</h2>
      <p style="font-size: 13px; line-height: 1.6; color: #475569; margin: 0 0 16px 0;">
        Your account has been created successfully on the AURA AI Decision Intelligence Platform.
      </p>
      <div style="background: #f1f5f9; border-radius: 8px; padding: 14px; margin-bottom: 20px;">
        <table style="width: 100%; font-size: 12px; border-collapse: collapse;">
          <tr><td style="color: #64748b; padding: 4px 0;">Full Name:</td><td style="font-weight: 600; color: #0f172a;">{full_name}</td></tr>
          <tr><td style="color: #64748b; padding: 4px 0;">Username:</td><td style="font-weight: 600; color: #0f172a; font-family: monospace;">{username}</td></tr>
          <tr><td style="color: #64748b; padding: 4px 0;">Email:</td><td style="font-weight: 600; color: #0f172a;">{email}</td></tr>
          <tr><td style="color: #64748b; padding: 4px 0;">Account Type:</td><td style="font-weight: 600; color: #4f46e5;">{account_type}</td></tr>
        </table>
      </div>
      <div style="text-align: center; margin: 24px 0;">
        <a href="{sign_in_url}" style="background: #4f46e5; color: #ffffff; text-decoration: none; padding: 10px 20px; font-size: 13px; font-weight: 600; border-radius: 8px; display: inline-block;">
          Sign In to AURA AI
        </a>
      </div>
      <p style="font-size: 11px; color: #94a3b8; line-height: 1.5; margin: 24px 0 0 0; border-top: 1px solid #f1f5f9; padding-top: 14px;">
        This automated notification was generated by the AURA AI Platform. If you did not create this account, please contact your platform administrator.
      </p>
    </div>
  </div>
</body>
</html>"""

        return EmailService._send_email_smtp(email, subject, text_content, html_content)

    @staticmethod
    def send_password_reset_email(
        full_name: str, 
        email: str, 
        reset_token: str
    ) -> Dict[str, Any]:
        """Generate and dispatch password reset email with secure expiring token link."""
        subject = "AURA AI — Password Reset Request"
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"

        text_content = (
            f"Hello {full_name},\n\n"
            f"A password reset request has been received for your AURA AI account.\n\n"
            f"You can reset your password by opening the following link in your browser:\n"
            f"{reset_url}\n\n"
            f"This link is single-use and will expire in 1 hour.\n\n"
            f"If you did not request a password reset, please ignore this email. Your account remains secure.\n\n"
            f"Best regards,\n"
            f"The AURA AI Security Team\n"
        )

        html_content = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; color: #1e293b; padding: 24px;">
  <div style="max-width: 560px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden;">
    <div style="background: #0a1024; padding: 24px; text-align: center;">
      <h1 style="color: #ffffff; font-size: 20px; margin: 0; font-weight: 800;">AURA AI</h1>
      <p style="color: #94a3b8; font-size: 11px; margin: 4px 0 0 0;">Password Reset Instructions</p>
    </div>
    <div style="padding: 24px;">
      <h2 style="font-size: 15px; font-weight: 700; margin: 0 0 12px 0;">Hello {full_name},</h2>
      <p style="font-size: 13px; line-height: 1.6; color: #475569; margin: 0 0 20px 0;">
        We received a request to reset the password for your AURA AI account. Click the button below to choose a new password:
      </p>
      <div style="text-align: center; margin: 24px 0;">
        <a href="{reset_url}" style="background: #4f46e5; color: #ffffff; text-decoration: none; padding: 10px 20px; font-size: 13px; font-weight: 600; border-radius: 8px; display: inline-block;">
          Reset Your Password
        </a>
      </div>
      <p style="font-size: 12px; color: #64748b; line-height: 1.5; margin: 16px 0 0 0;">
        This password reset link is valid for <strong>1 hour</strong> and can only be used once.
      </p>
      <p style="font-size: 11px; color: #94a3b8; line-height: 1.5; margin: 20px 0 0 0; border-top: 1px solid #f1f5f9; padding-top: 14px;">
        If you did not request this password reset, no action is required. Your password will not change until you access the link above and create a new one.
      </p>
    </div>
  </div>
</body>
</html>"""

        return EmailService._send_email_smtp(email, subject, text_content, html_content)

    @classmethod
    def send_password_reset_otp(
        cls,
        to_email: str,
        full_name: str,
        otp_code: str
    ) -> Dict[str, Any]:
        """Generate and dispatch password reset verification code email using dedicated template."""
        subject, text_content, html_content = render_password_reset_otp_email(
            to_email=to_email,
            full_name=full_name,
            otp_code=otp_code
        )
        return cls._send_email_smtp(to_email, subject, text_content, html_content)

    @staticmethod
    def send_email_verification(
        full_name: str,
        email: str,
        verification_token: str
    ) -> Dict[str, Any]:
        """Generate and dispatch email verification link."""
        subject = "AURA AI — Verify Your Email Address"
        verify_url = f"{settings.FRONTEND_URL}/verify-email?token={verification_token}"

        text_content = (
            f"Hello {full_name},\n\n"
            f"Please verify your email address for your AURA AI account by visiting:\n"
            f"{verify_url}\n\n"
            f"Best regards,\n"
            f"The AURA AI Team\n"
        )

        html_content = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; color: #1e293b; padding: 24px;">
  <div style="max-width: 560px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden;">
    <div style="background: #0a1024; padding: 24px; text-align: center;">
      <h1 style="color: #ffffff; font-size: 20px; margin: 0; font-weight: 800;">AURA AI</h1>
    </div>
    <div style="padding: 24px;">
      <h2 style="font-size: 15px; font-weight: 700; margin: 0 0 12px 0;">Verify your email address</h2>
      <p style="font-size: 13px; line-height: 1.6; color: #475569; margin: 0 0 20px 0;">
        Hello {full_name}, please confirm your email address by clicking below:
      </p>
      <div style="text-align: center; margin: 24px 0;">
        <a href="{verify_url}" style="background: #4f46e5; color: #ffffff; text-decoration: none; padding: 10px 20px; font-size: 13px; font-weight: 600; border-radius: 8px; display: inline-block;">
          Verify Email
        </a>
      </div>
    </div>
  </div>
</body>
</html>"""

        return EmailService._send_email_smtp(email, subject, text_content, html_content)
