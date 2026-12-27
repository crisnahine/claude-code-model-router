"""Sends what is in the outbox. Two of these run, on two hosts."""
import logging
import smtplib
import time
from email.message import EmailMessage

from hirebook import config, db
from hirebook.queries import outbox

log = logging.getLogger("hirebook.mail")
PAUSE = 10


def as_mail(row):
    mail = EmailMessage()
    mail["From"] = "desk@dunnock-hire.example"
    mail["To"] = row["recipient"]
    mail["Subject"] = row["subject"] or "Your hire"
    mail.set_content(row["body"])
    return mail


def send_batch(conn, smtp, send_text):
    """Send up to fifty messages. A message that fails is tried again in the next batch, five times in all."""
    rows = outbox.next_batch(conn)
    for row in rows:
        try:
            if row["channel"] == "mail":
                smtp.send_message(as_mail(row))
            else:
                send_text(row["recipient"], row["body"])
        except (smtplib.SMTPException, OSError) as error:
            outbox.mark_failed(conn, row["id"], str(error))
        else:
            outbox.mark_sent(conn, row["id"])
    return len(rows)


def run(send_text):
    while True:
        with db.connect(job=True) as conn, smtplib.SMTP(config.mail_host()) as smtp:
            sent = send_batch(conn, smtp, send_text)
        if not sent:
            time.sleep(PAUSE)
