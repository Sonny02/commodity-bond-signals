"""SMTP email helper matching weekly-macro-brief delivery conventions."""

from __future__ import annotations

import email.mime.application
import email.mime.multipart
import email.mime.text
import os
import smtplib
import sys
from pathlib import Path
from typing import Any


def get_smtp_config() -> dict[str, Any]:
    smtp_email = os.environ.get("SMTP_EMAIL", "").strip()
    return {
        "server": os.environ.get("SMTP_SERVER", "smtp.gmail.com").strip(),
        "port": int(os.environ.get("SMTP_PORT", "587")),
        "email": smtp_email,
        "password": os.environ.get("SMTP_APP_PASSWORD", "").replace(" ", "").strip(),
        "recipient": os.environ.get("RECIPIENT_EMAIL", smtp_email).strip(),
    }


def send_email_report(
    subject: str,
    html_content: str,
    attachment_path: Path | None = None,
    dry_run: bool = False,
) -> bool:
    """Send HTML email (and optional attachment) unless dry_run or SMTP credentials missing."""
    if dry_run:
        print("Dry-run mode enabled: skipping SMTP email delivery.")
        return False

    smtp_cfg = get_smtp_config()
    if not smtp_cfg["email"] or not smtp_cfg["password"]:
        print(
            "Notice: SMTP_EMAIL / SMTP_APP_PASSWORD not configured; skipping email delivery.",
            file=sys.stderr,
        )
        return False

    msg = email.mime.multipart.MIMEMultipart("mixed")
    msg["Subject"] = subject
    msg["From"] = smtp_cfg["email"]
    msg["To"] = smtp_cfg["recipient"]

    alt_part = email.mime.multipart.MIMEMultipart("alternative")
    alt_part.attach(email.mime.text.MIMEText(html_content, "html", "utf-8"))
    msg.attach(alt_part)

    if attachment_path is not None:
        attachment = email.mime.application.MIMEApplication(
            html_content.encode("utf-8"), _subtype="html"
        )
        attachment.add_header(
            "Content-Disposition",
            "attachment",
            filename=attachment_path.name,
        )
        msg.attach(attachment)

    with smtplib.SMTP(smtp_cfg["server"], smtp_cfg["port"]) as server:
        server.starttls()
        server.login(smtp_cfg["email"], smtp_cfg["password"])
        server.sendmail(smtp_cfg["email"], [smtp_cfg["recipient"]], msg.as_string())

    print(f"Successfully emailed report to {smtp_cfg['recipient']}!")
    return True
