"""Email via Gmail SMTP using an app password for the sending account."""
import smtplib
from email.message import EmailMessage
from html import escape
from typing import Dict, List, Tuple

from . import config
from .models import Listing, Verdict

Hit = Tuple[Listing, Verdict]


def _card(listing: Listing, verdict: Verdict) -> str:
    img = f'<img src="{escape(listing.image_urls[0], quote=True)}" width="260"><br>' if listing.image_urls else ""
    return (
        f'<p>{img}<b>{escape(verdict.model)}</b> on {escape(listing.source)}: '
        f'<a href="{escape(listing.url, quote=True)}">{escape(listing.title or listing.url)}</a><br>'
        f'Price: {escape(listing.price or "not shown")}'
        f'{" | " + escape(listing.location) if listing.location else ""}<br>'
        f'<i>{escape(verdict.reason)}</i></p>'
    )


def matches_html(matches: List[Hit], possibles: List[Hit]) -> str:
    parts = []
    if matches:
        parts.append("<h2>Matches</h2>" + "".join(_card(l, v) for l, v in matches))
    if possibles:
        parts.append("<h2>Possible matches (less certain)</h2>" + "".join(_card(l, v) for l, v in possibles))
    return "".join(parts)


def heartbeat_html(stats: Dict[str, int]) -> str:
    rows = "".join(f"<li>{escape(k)}: {v}</li>" for k, v in sorted(stats.items()))
    return ("<p>Grater Finder is still running. Totals since the last weekly summary:</p>"
            f"<ul>{rows or '<li>no runs recorded</li>'}</ul>"
            "<p>A source with errors, or one that is missing from this list, needs attention.</p>")


def send(subject: str, html: str) -> None:
    if config.DRY_RUN:
        print(f"--- DRY RUN email: {subject}\n{html}\n---")
        return
    user, password = config.env("GMAIL_USER"), config.env("GMAIL_APP_PASSWORD")
    to = config.env("ALERT_TO") or user
    if not (user and password):
        raise RuntimeError("GMAIL_USER and GMAIL_APP_PASSWORD must be set to send email")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content("This message needs an HTML-capable mail reader.")
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(user, password.replace(" ", ""))
        smtp.send_message(msg)
