"""The mail after a night in which something wasn't good."""
from strongroom import config, mail


def line(conn, scan, place, result, repaired):
    item = conn.execute("SELECT * FROM items WHERE id = ?", (scan["item_id"],)).fetchone()
    outcome = "repaired" if repaired else "NOT repaired"
    return f"- {item['reference']} ({item['title']}), scan {scan['number']}, {place}: {result}, {outcome}"


def send(conn, lines):
    count = len(lines)
    subject = f"{count} damaged cop{'y' if count == 1 else 'ies'} found last night"
    mail.queue(conn, config.ARCHIVISTS, subject, "\n".join(["The checks of the night found:", ""] + lines))
