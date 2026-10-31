import smtplib
from email.message import EmailMessage

from app.core.config import settings


def send_otp_email(*, recipient: str, code: str, purpose: str) -> None:
    if not all((settings.smtp_host, settings.smtp_from_email)):
        raise RuntimeError("SMTP is not configured. Set SMTP_HOST and SMTP_FROM_EMAIL.")

    if settings.smtp_use_ssl:
        client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20)
    else:
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)

    subject, heading, description = (
        (
            "Verify your email address",
            "Verify your email",
            "Use this code to verify your account.",
        )
        if purpose == "email_verification"
        else (
            "Reset your password",
            "Password reset",
            "Use this code to reset your password.",
        )
    )
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    message["To"] = recipient
    message.set_content(
        f"{heading}\n\n{description}\n\nYour verification code is: {code}\n\n"
        f"This code expires in {settings.email_otp_expiry_minutes} minutes. "
        "If you did not request this, you can ignore this email."
    )
    try:
        client.ehlo()
        if settings.smtp_use_tls and not settings.smtp_use_ssl:
            client.starttls()
            client.ehlo()
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(message)
    finally:
        try:
            client.quit()
        except Exception:
            client.close()
