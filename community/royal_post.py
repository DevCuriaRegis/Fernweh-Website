"""Royal Post local development outbox."""
import hashlib, os, re, sqlite3, ssl, sys, time
from dataclasses import dataclass
from email.message import EmailMessage
from email.headerregistry import Address
from email.utils import make_msgid, formatdate
from pathlib import Path

USER = "mail@fernweh.test"

@dataclass(frozen=True)
class Settings:
    sender: str = USER
    name: str = "Curia Regis Account Services"
    reply: str = "mail@fernweh.test"
    hourly: int = 1
    daily: int = 3
    max_bytes: int = 131072
    connect: int = 8
    operation: int = 15

def mailbox(value):
    if len(value)>254 or not re.fullmatch(r"[a-zA-Z0-9_+%-]+(?:\.[a-zA-Z0-9_+%-]+)*@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+", value):
        raise ValueError
    return Address(addr_spec=value)

def compose(to, subject, plain, html=None, cfg=Settings()):
    msg = EmailMessage()
    msg["To"] = mailbox(to)
    msg["From"] = Address(cfg.name, addr_spec=str(mailbox(cfg.sender)))
    msg["Reply-To"] = mailbox(cfg.reply)
    msg["Subject"] = subject
    msg["Date"] = formatdate()
    msg["Message-ID"] = make_msgid(domain=cfg.sender.split("@")[1])
    msg.set_content(plain, charset="utf-8", cte="quoted-printable")
    if html:
        msg.add_alternative(html, subtype="html", charset="utf-8", cte="quoted-printable")
    return msg


def deliver(kind,event,to,subject,plain,html=None,cfg=Settings()):
    import secrets
    out=Path(os.environ["STATE_DIRECTORY"])/"outbox"
    out.mkdir(mode=0o700,exist_ok=True)
    (out/(secrets.token_hex(16)+".eml")).write_bytes(compose(to,subject,plain,html,cfg).as_bytes())
    return "accepted"
