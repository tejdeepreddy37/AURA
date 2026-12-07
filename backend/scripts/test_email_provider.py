#!/usr/bin/env python3
"""
AURA AI — System Email Provider Verification Tool
Safely inspects runtime email provider configuration and executes a test delivery.
Guarantees:
- Never prints passwords, tokens, or secret values.
- Checks connectivity, encryption (TLS/SSL), and authentication.
- Does not generate or send OTP codes.
"""
import sys
import os
from pathlib import Path

# Ensure backend root is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.services.email_service import EmailService


def main():
    recipient = sys.argv[1] if len(sys.argv) > 1 else settings.SMTP_SENDER

    print("==================================================")
    print("      AURA AI — Email Provider Verification      ")
    print("==================================================")
    
    status = EmailService.validate_configuration()
    
    print("\n[Configuration Status]")
    print(f"  SMTP_HOST:         {status['host'] or '<EMPTY>'}")
    print(f"  SMTP_PORT:         {status['port']}")
    print(f"  SMTP_SENDER:       {status['sender'] or '<EMPTY>'}")
    print(f"  SMTP_USE_TLS:      {status['use_tls']}")
    print(f"  SMTP_USE_SSL:      {status['use_ssl']}")
    print(f"  SMTP_USERNAME:     {status['username_status']}")
    print(f"  SMTP_PASSWORD:     {status['password_status']}")
    print(f"  Provider Config:   {'CONFIGURED' if status['configured'] else 'INCOMPLETE'}")

    if not status["configured"]:
        missing = ", ".join(status["missing_fields"]) if status["missing_fields"] else "Incomplete settings"
        print(f"\n[Status: BLOCKED] Email provider is not ready.")
        print(f"  Missing required field(s): {missing}")
        print("\nOperator Action Required:")
        if "SMTP_PASSWORD" in status["missing_fields"]:
            print("  1. In backend/.env, enter your Google App Password:")
            print("     SMTP_PASSWORD=<your_16_character_app_password>")
            print("  2. Ensure SMTP_USERNAME is set to your Gmail address.")
            print("  3. Re-run this script to verify delivery.")
        return 1

    print(f"\n[Dispatching Test Email]")
    print(f"  Destination:       {recipient}")
    print("  Connecting to SMTP provider...")

    res = EmailService.send_test_email(recipient)

    print(f"\n[Delivery Result]")
    print(f"  Sent:              {res.get('sent')}")
    print(f"  Status:            {res.get('status')}")
    print(f"  Reason:            {res.get('reason')}")
    print(f"  Message:           {res.get('message')}")

    if res.get("sent"):
        print("\n[SUCCESS] Test email was accepted by the SMTP provider.")
        print(f"Please check the destination inbox ({recipient}) including Spam/Junk.")
        return 0
    else:
        print("\n[FAILED] SMTP provider rejected the transaction.")
        print(f"Error: {res.get('message')}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
