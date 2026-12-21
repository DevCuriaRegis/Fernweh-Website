import settings
# Verification transport. Delivery requires explicit configuration.
import hashlib, os, re, smtplib, sqlite3, ssl, sys, time
from dataclasses import dataclass
from email.message import EmailMessage
from email.headerregistry import Address
from email.utils import make_msgid, formatdate
from pathlib import Path

USER = settings.mail['user']

@dataclass(frozen=True)
class Settings:
    sender: str = settings.mail['sender']
    name: str = settings.mail['identity']
    reply: str = settings.mail['reply']
    hourly: int = settings.mail['hourly']
    daily: int = settings.mail['daily']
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

def reserve(db, key, cfg):
    # Commit before DATA. Never replay an ambiguous submission.
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, stamp INTEGER, accepted INTEGER DEFAULT 0)")
        if db.execute("SELECT 1 FROM attempts WHERE id=?", (key,)).fetchone():
            return "duplicate"
        now = int(time.time())
        for seconds, limit in [(3600,cfg.hourly),(86400,cfg.daily)]:
            if db.execute("SELECT count(*) FROM attempts WHERE stamp>?",(now-seconds,)).fetchone()[0]>=limit:
                return "limit"
        db.execute("INSERT INTO attempts(id,stamp) VALUES (?,?)",(key,now))

def deliver(kind, event, to, subject, plain, html=None, cfg=Settings()):
    if not (kind == "verification" and settings.LIVE and os.environ.get("CREDENTIALS_DIRECTORY")):
        return "disabled"
    stage = "invalid message"
    try:
        msg = compose(to,subject,plain,html,cfg)
        if len(msg.as_bytes()) > cfg.max_bytes:
            return "oversize"
        key = hashlib.sha256((kind+"|"+event).encode()).hexdigest()
        stage = "credential unavailable"
        secret = (Path(os.environ["CREDENTIALS_DIRECTORY"])/"smtp").read_text().rstrip("\n")
        if not secret or not secret.isprintable():
            return stage
        stage = "state unavailable"
        db = sqlite3.connect(Path(os.environ["STATE_DIRECTORY"])/"post.db",timeout=3)
        blocked = reserve(db,key,cfg)
        if blocked:
            return blocked
        stage = "connection failed"
        smtp = smtplib.SMTP_SSL(settings.mail['host'],settings.mail['port'],timeout=cfg.connect,
                                context=ssl.create_default_context())
        try:
            smtp.sock.settimeout(cfg.operation)
            stage = "authentication failed"
            smtp.login(USER,secret)
            stage = "submission uncertain"
            smtp.send_message(msg,from_addr=cfg.sender,to_addrs=[to])
            stage = "accepted, ledger update uncertain"
            with db:
                db.execute("UPDATE attempts SET accepted=1 WHERE id=?",(key,))
            stage = "accepted"
            smtp.quit()
        finally:
            smtp.close()
        return stage
    except Exception:
        return stage
