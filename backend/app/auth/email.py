from email.message import EmailMessage
import aiosmtplib

from app.config import get_settings


async def send_otp_email(to_email: str, code: str, purpose: str) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email

    if purpose == "email_verify":
        msg["Subject"] = "Ideaboard — Verify your email"
        body = (
            f"Welcome to Ideaboard.\n\n"
            f"Your verification code is: {code}\n\n"
            f"This code expires in 10 minutes."
        )
    else:
        msg["Subject"] = "Ideaboard — Password reset code"
        body = (
            f"We received a request to reset your Ideaboard password.\n\n"
            f"Your reset code is: {code}\n\n"
            f"This code expires in 10 minutes. If you didn't request this, ignore this email."
        )

    msg.set_content(body)

    kwargs: dict = {
        "hostname": settings.smtp_host,
        "port": settings.smtp_port,
        "use_tls": settings.smtp_use_tls,
    }
    if settings.smtp_user:
        kwargs["username"] = settings.smtp_user
        kwargs["password"] = settings.smtp_password

    await aiosmtplib.send(msg, **kwargs)
