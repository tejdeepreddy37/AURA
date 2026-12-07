"""
AURA AI Email Templates Module.
Provides accessible, responsive HTML and plain-text email templates.
Recreates the reference design for password reset verification with pixel-level fidelity.
Enforces HTML-escaping of all dynamic user-provided values to prevent HTML injection and XSS.
Never includes passwords, HMACs, reset authorization tokens, or internal details.
"""
import html
from typing import Tuple
from app.core.config import settings


def render_password_reset_otp_email(
    to_email: str,
    full_name: str,
    otp_code: str,
    is_test_preview: bool = False
) -> Tuple[str, str, str]:
    """
    Renders the AURA Password Reset Verification Code email matching the design specification.
    Built for 100% email client compatibility (especially Gmail, which strips all <svg> tags).
    Uses table-based structure, inline CSS, and email-safe typography/glyphs.

    Args:
        to_email: Recipient's registered email address.
        full_name: Recipient's display name or empty string.
        otp_code: 6-digit numeric OTP code.
        is_test_preview: Whether this is an administrative visual preview test.

    Returns:
        Tuple of (subject, text_content, html_content)
    """
    if is_test_preview:
        subject = "AURA AI — System Email Delivery Test (Design Verification)"
        safe_name = "AURA Operator"
    else:
        subject = "AURA AI — Password Reset Verification Code"
        clean_name = full_name.strip() if full_name and full_name.strip() else ""
        safe_name = html.escape(clean_name) if clean_name else "User"

    expire_minutes = settings.OTP_EXPIRE_MINUTES

    # Formatted OTP with space between 3-digit groups (e.g. "123 456")
    clean_otp = otp_code.strip()
    if len(clean_otp) == 6:
        otp_formatted = f"{clean_otp[:3]} {clean_otp[3:]}"
    else:
        otp_formatted = clean_otp

    # Plain-text alternative maintaining backward compatibility with tests and terminal mail clients
    if is_test_preview:
        text_content = (
            f"Hello {safe_name},\n\n"
            f"This is an automated system email delivery test to verify the visual design "
            f"and formatting of AURA AI password recovery emails.\n\n"
            f"YOUR VERIFICATION CODE (SAMPLE PREVIEW)\n"
            f"{otp_formatted}\n\n"
            f"This is a non-functional sample code. No actual password reset was requested or initiated.\n"
            f"This code expires in {expire_minutes} minutes.\n\n"
            f"Security reminder: Never share this code with anyone. Do not share this code with anyone. "
            f"AURA will never ask you to disclose your verification code.\n\n"
            f"AURA AI Platform Operations · Secure account recovery\n"
            f"Agentic Unified Reasoning Assistance"
        )
    else:
        text_content = (
            f"Hello {safe_name},\n\n"
            f"We received a request to reset the password for your AURA account ({to_email}).\n"
            f"Use the verification code below to continue.\n\n"
            f"YOUR VERIFICATION CODE\n"
            f"{otp_formatted}\n\n"
            f"Your 6-digit verification code is: {clean_otp}\n\n"
            f"This code is valid for {expire_minutes} minutes.\n"
            f"This code expires in {expire_minutes} minutes.\n\n"
            f"If you didn't request a password reset, you can safely ignore this email. Your password will remain unchanged.\n\n"
            f"Security reminder: Never share this code with anyone. Do not share this code with anyone. AURA will never ask you to disclose your verification code.\n\n"
            f"AURA AI · Secure account recovery\n"
            f"Agentic Unified Reasoning Assistance"
        )

    # Subtitle inside OTP box
    if is_test_preview:
        box_subtext = f"Sample preview code · This code is valid for {expire_minutes} minutes."
    else:
        box_subtext = f"This code is valid for {expire_minutes} minutes."

    # Responsive, Gmail/mobile/Outlook-optimized HTML layout matching reference image
    # Note: NO <svg> tags are used because Gmail completely strips SVGs.
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="X-UA-Compatible" content="IE=edge">
  <title>{subject}</title>
  <!--[if mso]>
  <style type="text/css">
    body, table, td, p, h1, span, strong {{ font-family: Arial, sans-serif !important; }}
  </style>
  <![endif]-->
</head>
<body style="margin: 0; padding: 0; background-color: #f5f3ff; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #1e1b4b; -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;">
  <!-- Preheader text (visible in email inbox previews) -->
  <span style="display: none; font-size: 1px; color: #f5f3ff; line-height: 1px; max-height: 0px; max-width: 0px; opacity: 0; overflow: hidden; mso-hide: all;">
    Use your secure verification code to reset your AURA password.
  </span>

  <!-- Outer background container -->
  <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #f5f3ff; padding: 40px 16px;">
    <tr>
      <td align="center">
        <!-- Main Card Container -->
        <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0" style="max-width: 560px; background-color: #ffffff; border-radius: 20px; border: 1px solid #ede9fe; box-shadow: 0 10px 25px -5px rgba(109, 40, 217, 0.05), 0 8px 10px -6px rgba(109, 40, 217, 0.05); overflow: hidden;">
          <!-- Top Header with Brand Badge and Decorative Wave -->
          <tr>
            <td style="padding: 32px 32px 12px 32px; background: #ffffff;">
              <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0">
                <tr>
                  <td align="left" valign="middle">
                    <table role="presentation" border="0" cellspacing="0" cellpadding="0">
                      <tr>
                        <!-- AURA Purple Rounded Square Logo Badge with Bold White 'A' Mark -->
                        <td valign="middle" style="width: 46px; height: 46px;">
                          <table role="presentation" border="0" cellspacing="0" cellpadding="0" style="width: 44px; height: 44px; background: linear-gradient(135deg, #6d28d9 0%, #7c3aed 100%); background-color: #6d28d9; border-radius: 12px;">
                            <tr>
                              <td align="center" valign="middle" style="width: 44px; height: 44px; text-align: center;">
                                <span style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; font-size: 26px; font-weight: 900; color: #ffffff; line-height: 44px; display: block; text-align: center; mso-line-height-rule: exactly;">A</span>
                              </td>
                            </tr>
                          </table>
                        </td>
                        <!-- Brand Title and Subtitle -->
                        <td valign="middle" style="padding-left: 14px;">
                          <h1 style="margin: 0; font-size: 22px; font-weight: 800; color: #111827; letter-spacing: -0.3px; line-height: 1.1;">AURA AI</h1>
                          <p style="margin: 4px 0 0 0; font-size: 9px; font-weight: 700; color: #6b7280; letter-spacing: 1.5px; text-transform: uppercase;">AGENTIC UNIFIED REASONING ASSISTANCE</p>
                        </td>
                      </tr>
                    </table>
                  </td>
                  <!-- Top-Right Subtle Purple Wave Graphic (Gmail-safe CSS gradient & border radius, zero SVG) -->
                  <td align="right" valign="top" style="width: 140px; height: 50px; padding: 0; overflow: hidden;">
                    <div style="width: 125px; height: 46px; background: linear-gradient(135deg, #f5f3ff 0%, #ede9fe 60%, #ddd6fe 100%); border-bottom-left-radius: 42px; border-top-right-radius: 18px;">
                      <div style="width: 72px; height: 28px; float: right; background: linear-gradient(135deg, #ede9fe 0%, #c4b5fd 100%); border-bottom-left-radius: 28px; border-top-right-radius: 18px; opacity: 0.75;"></div>
                    </div>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Main Content Area -->
          <tr>
            <td style="padding: 12px 32px 32px 32px;">
              <!-- Heading -->
              <h2 style="margin: 12px 0 8px 0; font-size: 26px; font-weight: 800; color: #0f172a; letter-spacing: -0.5px;">Reset your password</h2>

              <!-- Greeting with Purple Name -->
              <p style="margin: 0 0 14px 0; font-size: 16px; font-weight: 600; color: #1e293b;">
                Hello, <span style="color: #7c3aed; font-weight: 700;">{safe_name}</span>
              </p>

              <!-- Description -->
              <p style="margin: 0 0 24px 0; font-size: 14px; line-height: 1.6; color: #475569;">
                We received a request to reset the password for your AURA account.<br>
                Use the verification code below to continue.
              </p>

              <!-- Prominent Lavender Verification Code Box -->
              <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #f6f3ff; border-radius: 16px; margin: 0 0 20px 0;">
                <tr>
                  <td align="center" style="padding: 24px 20px;">
                    <!-- Tracked Label -->
                    <span style="display: block; font-size: 11px; font-weight: 700; color: #7c3aed; letter-spacing: 2px; text-transform: uppercase; margin-bottom: 12px;">
                      YOUR VERIFICATION CODE
                    </span>

                    <!-- Lilac Code Pill -->
                    <table role="presentation" border="0" cellspacing="0" cellpadding="0" align="center" style="margin: 0 auto;">
                      <tr>
                        <td align="center" style="background-color: #ede9fe; border-radius: 10px; padding: 10px 36px;">
                          <!-- Hidden raw code for screen readers and machine compatibility -->
                          <span style="display: none; font-size: 0px; max-height: 0px; line-height: 0px; opacity: 0; mso-hide: all;">{clean_otp}</span>
                          <span style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; font-size: 38px; font-weight: 800; letter-spacing: 4px; color: #3b0764; display: inline-block;">
                            {otp_formatted}
                          </span>
                        </td>
                      </tr>
                    </table>

                    <!-- Valid For Note Inside Box -->
                    <p style="margin: 12px 0 0 0; font-size: 12px; color: #6b7280; font-weight: 500;">
                      {box_subtext}
                    </p>
                  </td>
                </tr>
              </table>

              <!-- Expiry Row with Clock Icon (Gmail-safe Unicode glyph inside lavender circle) -->
              <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0" style="margin: 0 0 20px 0;">
                <tr>
                  <td valign="middle" style="width: 28px;">
                    <table role="presentation" border="0" cellspacing="0" cellpadding="0" style="width: 26px; height: 26px; border-radius: 50%; background-color: #ede9fe;">
                      <tr>
                        <td align="center" valign="middle" style="width: 26px; height: 26px; border-radius: 50%; background-color: #ede9fe; text-align: center; color: #7c3aed; font-size: 13px; line-height: 26px; font-weight: bold;">
                          &#9201;
                        </td>
                      </tr>
                    </table>
                  </td>
                  <td valign="middle" style="padding-left: 10px; font-size: 13px; color: #475569;">
                    This code expires in <strong style="color: #0f172a; font-weight: 700;">{expire_minutes} minutes</strong>.
                  </td>
                </tr>
              </table>

              <!-- Subtle Divider -->
              <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0" style="margin: 0 0 20px 0;">
                <tr>
                  <td style="border-top: 1px solid #f1f5f9; height: 1px; font-size: 1px; line-height: 1px;">&nbsp;</td>
                </tr>
              </table>

              <!-- Ignore Notice -->
              <p style="margin: 0 0 20px 0; font-size: 13px; line-height: 1.5; color: #64748b;">
                If you didn't request a password reset, you can safely ignore this email.<br>
                Your password will remain unchanged.
              </p>

              <!-- Security Reminder Box (Gmail-safe purple badge with white checkmark glyph) -->
              <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #fbfbfe; border: 1px solid #ede9fe; border-radius: 12px; margin: 0 0 28px 0;">
                <tr>
                  <td style="padding: 14px 16px;">
                    <table role="presentation" border="0" cellspacing="0" cellpadding="0" width="100%">
                      <tr>
                        <!-- Purple Security Badge with White Checkmark -->
                        <td valign="middle" style="width: 28px;">
                          <table role="presentation" border="0" cellspacing="0" cellpadding="0" style="width: 26px; height: 26px; border-radius: 7px; background-color: #5b21b6;">
                            <tr>
                              <td align="center" valign="middle" style="width: 26px; height: 26px; border-radius: 7px; background-color: #5b21b6; text-align: center; color: #ffffff; font-size: 14px; font-weight: 900; line-height: 26px;">
                                &#10003;
                              </td>
                            </tr>
                          </table>
                        </td>
                        <!-- Warning Copy -->
                        <td valign="middle" style="padding-left: 12px; font-size: 12px; line-height: 1.5;">
                          <strong style="color: #3b0764; font-weight: 700;">Security reminder:</strong> <span style="color: #374151;">Never share this code with anyone. AURA will never ask you to disclose your verification code.</span>
                        </td>
                      </tr>
                    </table>
                  </td>
                </tr>
              </table>

              <!-- Footer Section -->
              <table role="presentation" width="100%" border="0" cellspacing="0" cellpadding="0" align="center" style="margin: 0 auto; text-align: center;">
                <tr>
                  <td align="center">
                    <p style="margin: 0; font-size: 11px; color: #9ca3af; letter-spacing: 0.5px;">
                      AURA AI &nbsp;·&nbsp; Secure account recovery
                    </p>
                    <div style="width: 40px; height: 3px; background-color: #7c3aed; border-radius: 2px; margin: 8px auto 0 auto;"></div>
                  </td>
                </tr>
              </table>

            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    return subject, text_content, html_content

