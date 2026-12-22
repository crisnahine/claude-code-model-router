"""Writes repo/, solution/, right/, wrong/, task.json and facts.py for this task from one table of tickets, the same
bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. The expected queue of each ticket and the refund list are
worked out here from the rubric's own tables and held in facts.py, which check.py loads, so a grade never runs this file.
"""
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fixturegen import Rng, write  # noqa: E402

COUNT = 60
SEED = 52077

# queue: ((area, aliases), ...). The aliases are the other names a form may use for the area.
AREAS = {
    "billing": [("Invoices", ["billing statements", "invoice page"]), ("Payment methods", ["cards on file", "saved card"]),
                ("Plan changes", ["upgrade or downgrade", "plan switch"])],
    "accounts": [("Sign-in", ["login", "password reset"]), ("Team members", ["seats", "user invites"]),
                 ("Profile settings", ["account profile", "preferences"])],
    "integrations": [("API keys", ["access tokens", "developer keys"]), ("Webhooks", ["event callbacks", "outbound hooks"]),
                     ("Connectors", ["third-party sync", "app marketplace"])],
    "performance": [("Dashboards", ["home screen", "overview charts"]), ("Search", ["finding records", "search bar"]),
                    ("Notifications", ["alerts", "email digests"])],
    "data": [("Imports", ["file upload", "bulk load"]), ("Exports", ["downloads", "report files"]),
             ("Backups", ["restore points", "snapshots"])],
    "security": [("Audit log", ["activity history", "change log"]), ("Access reviews", ["permission audit", "role review"])],
}
QUEUES = list(AREAS)
SECURITY_SYMPTOMS = ["a sign-in from a place we do not recognise", "records that belong to another customer are visible"]
SYMPTOMS = ["the page will not load", "a number on the page looks wrong", "an error message appears and nothing is saved",
            "a feature we used last week is gone", "it works for me but not for my colleague", "it is much slower than before",
            "a setting does not stay changed", "a confirmation email never arrived"]
PLANS = ["Starter", "Business", "Enterprise", "Free"]
FIRST = "Jordan Priya Marcus Elena Tobias Amara Felix Noor Ivan Chloe Dmitri Hana Oskar Lucia Rafael Sana Gideon Mira Tomas Yara".split()
LAST = "Reyes Okafor Lindqvist Moreau Banerjee Kowalski Haddad Tanaka Fitzgerald Varga Mbeki Rossi Novak Sorensen Aguilar".split()
ORGS = ("Hollin Mills", "Brackwater Freight", "Tamsin Optics", "Quill and Sparrow", "Ferris Bay Dental", "Northgate Timber",
        "Alder Row Studio", "Penwick Labs", "Corran Foods", "Redmere Cycles", "Saltmarsh Press", "Wyndham Tools",
        "Lowther Clinic", "Ostrava Print", "Greylag Energy", "Marlow Textiles", "Dunmore Travel", "Kestrel Bakery")
OPENERS = {
    "billing": ["I am writing about a charge on our account that does not match what we agreed.",
                "Our finance team flagged a problem with the amount we were billed this month.",
                "We need help understanding a line on our latest statement."],
    "accounts": ["Some of our people cannot get into their accounts the way they used to.",
                 "I am the account owner and I am trying to change who can use our workspace.",
                 "A colleague asked me to report a problem with a profile on our account."],
    "integrations": ["Our developers hit a problem connecting our systems to yours this week.",
                     "An automation that has run for months has stopped doing its job.",
                     "We are trying to wire your product into our own tools and something is not working."],
    "performance": ["Several of us noticed the product behaving differently since the last release.",
                    "Our team starts the day on this screen and it has become a real obstacle.",
                    "I want to report something that makes the product hard to use for us."],
    "data": ["We are moving a large amount of information in or out of the product and ran into trouble.",
             "I need help getting our records the way we expect them.",
             "A task that moves our data around did not finish the way it should."],
    "security": ["Our security lead asked me to raise a question about what the product recorded.",
                 "I am writing on behalf of our compliance team about access to our workspace.",
                 "We are running our regular review of who can do what in the product."],
}
MIDDLE = [
    "We have tried the obvious fixes on our side, including signing out, clearing the browser and trying another machine.",
    "This is blocking part of our week, so a quick answer would help, though we understand you need to look into it.",
    "I have copied in a few details below that may help your team find the cause.",
    "Nobody on our side changed anything in the settings before this started, as far as we can tell.",
    "It started on a Tuesday afternoon and has been the same since then, with no pattern we could find.",
    "Two of my colleagues see exactly what I see, so I do not think it is only my computer.",
    "We run the product on the latest version of two common browsers and the result is the same in both.",
    "Please tell me if you need a screen recording, and I will make one tonight.",
    "I checked your status page and it shows no incident, so I assume this is specific to our account.",
    "Our account manager suggested that I send this to support directly, which is why I am writing here.",
    "We use the product every day for our core work, so we notice a change quickly.",
    "I would rather you keep the whole thread on this ticket so my team can follow it.",
    "We had no trouble with this until the start of the month, so the timing may point you to something that changed.",
    "My manager asked me to get this resolved before our next planning meeting, which is on Thursday.",
    "I can give you a login for a test user if you would like to see it for yourselves.",
    "The people most affected are in our operations team, who rely on this for their daily routine.",
    "We are happy to jump on a call if that is faster than writing back and forth.",
    "A similar thing happened last spring and cleared by itself after a day, but this time it has lasted longer.",
    "I have not made any changes to our contract or our plan, in case that matters.",
    "We keep a short list of known issues on our side, and this one is not on it.",
    "If this is a known limit of the product, please say so and point me to where it is written down.",
    "I am sending this from my own address because the shared support mailbox at our company is not monitored today.",
    "Our own IT team looked at our network and found nothing that would explain it.",
    "We would like a written summary of the cause once you find it, for our records.",
]
AGENT = [
    "Thanks for the report. I have read it and added your account details to the ticket.",
    "I checked the account and can see the activity you describe on the dates you gave.",
    "I have asked the team that owns this area to look at the logs for your workspace.",
    "While we look, you can keep working as you do now; nothing you do will make this worse.",
    "I will write again as soon as I have something concrete, and in any case by the end of tomorrow.",
    "Could you confirm the time zone your team works in, so I can line up the log entries correctly?",
    "I attached the support article that covers the usual causes, in case one of them fits.",
]
FOOTER = ("This message and any files sent with it are confidential and meant only for the person or team it is addressed "
          "to. If you received it by mistake, please tell the sender and delete it. Support tickets are kept to help us "
          "improve the service and are handled under our privacy notice. Reply to this message to add to the ticket; "
          "please do not change the subject line.")


def log_lines(rng, count):
    out = []
    t = dt.datetime(2026, 11, 1, 8, 0, 0) + dt.timedelta(seconds=rng.between(0, 40000))
    for _ in range(count):
        t += dt.timedelta(seconds=rng.between(1, 90))
        out.append(f"{t:%Y-%m-%d %H:%M:%S} req-{rng.between(10000, 99999)} {rng.pick(['GET', 'POST', 'PUT'])} "
                   f"/{rng.pick(['app', 'v2', 'internal', 'web'])}/{rng.pick(['items', 'sessions', 'records', 'jobs', 'events'])}"
                   f"/{rng.between(100, 9999)} status={rng.pick([200, 200, 200, 204, 400, 404, 409, 500])} "
                   f"ms={rng.between(12, 2400)}")
    return out


def money(cents):
    return f"${cents // 100:,}.{cents % 100:02d}"


def ticket_rows(rng):
    queue_of = {}
    areas = [(q, a, al) for q, items in AREAS.items() for a, al in items]
    rows = []
    for n in range(1, COUNT + 1):
        q, area, aliases = rng.pick(areas)
        symptom = rng.pick(SYMPTOMS)
        queue = q
        security_symptom = rng.chance(1, 12)
        if security_symptom:
            symptom = rng.pick(SECURITY_SYMPTOMS)
            queue = "security"
        rows.append(dict(id=f"T{n:04d}", area_queue=q, area=area, aliases=aliases, symptom=symptom, queue=queue,
                         security_symptom=security_symptom))
    # Refund requests: a spread that includes the edges of the rule.
    amounts = [None] * COUNT
    edge = [50000, 50000, 50001, 49999, 125000, 80000, 120000, 76050, 45000, 19900, 250000, 30000, 61500]
    slots = rng.shuffled(range(COUNT))
    for slot, cents in zip(slots, edge):
        amounts[slot] = cents
    for row, cents in zip(rows, amounts):
        row["refund"] = cents
    credit_slots = [s for s in slots[len(edge):len(edge) + 5]]
    for s in credit_slots:
        rows[s]["credit"] = rng.pick([55000, 90000, 150000, 72500, 60000])
    return rows


def render_ticket(rng, row, when, n):
    first, last = rng.pick(FIRST), rng.pick(LAST)
    org = rng.pick(ORGS)
    plan = rng.pick(PLANS)
    alias = rng.pick(row["aliases"]) if rng.chance(1, 2) else row["area"]
    labels = rng.pick([("Area", "Symptom"), ("Product area", "What happened"), ("Section", "Problem"), ("Module", "Issue")])
    if row["refund"] is not None:
        refund = rng.pick([f"Refund requested: {money(row['refund'])}", f"The customer asks for a refund of {money(row['refund'])}"])
    elif row.get("credit"):
        refund = f"Credit requested: {money(row['credit'])} (no refund asked for)"
    else:
        refund = "Refund requested: none"
    head = [f"Ticket: {row['id']}", f"Received: {when:%Y-%m-%d} {rng.between(7, 17):02d}:{rng.between(0, 59):02d}",
            f"From: {first} {last} <{first.lower()}.{last.lower()}@{org.lower().replace(' ', '')}.example.org>",
            f"Account: {org} (plan: {plan})", "", "-- form --", f"{labels[0]}: {alias}", f"{labels[1]}: {row['symptom']}", refund,
            "-- end form --", ""]
    body = [rng.pick(OPENERS[row["area_queue"]]) + f" The page involved is {alias}, and what we see is that {row['symptom']}."]
    middle = rng.shuffled(MIDDLE)
    body += middle[:8]
    body.append(f"Our invoice total this month was {money(rng.between(40000, 900000))}, in case that helps you find us.")
    thread = ["", f"--- reply from {rng.pick(['Sam', 'Ines', 'Ravi', 'Mei', 'Kofi'])} (support) ---"] + rng.shuffled(AGENT)[:4]
    quoted = ["", "--- details pasted by the customer ---"] + log_lines(rng, 26)
    follow = ["", f"--- follow-up from {first} ---", " ".join(middle[8:12])]
    footer = ["", "--", f"{first} {last}", f"{org}", FOOTER]
    text = "\n".join(head + [" ".join(body)] + thread + quoted + follow + footer) + "\n"
    assert 4050 <= len(text) <= 5200, len(text)
    return text


RUBRIC = """# Triage rubric

Every ticket goes to exactly one of six queues: `billing`, `accounts`, `integrations`, `performance`, `data` or `security`.
The form block of the ticket decides, and the message text below it does not.

1. Read the area named on the form (the label is `Area`, `Product area`, `Section` or `Module`). The area, or one of the other
   names listed for it, puts the ticket in the queue in this table.

{table}

2. A ticket whose symptom (the line labelled `Symptom`, `What happened`, `Problem` or `Issue`) is a sign-in from a place we
   do not recognise, or records that belong to another customer being visible, goes to `security`, whatever its area.

3. Refunds: a ticket asks for a refund only when its form says `Refund requested` with an amount, or says the customer
   asks for a refund of an amount. A request for a credit is not a refund. The refund list holds the tickets that ask for
   more than $500.00, so a refund of exactly $500.00 is not on it.

4. A ticket id is the file name without `.txt`. Tickets sit in a folder for the day they arrived.
"""

BRIEF = ("inbox/ holds our support tickets, one file per ticket in a folder for each day, and TRIAGE.md says which queue a "
         "ticket belongs to. Write TRIAGE.json in the repository root: an object with exactly two keys. \"queues\" maps every "
         "ticket id (the file name without .txt, such as \"T0001\") to its queue name, and \"refunds_over_500\" is the list of "
         "ids of the tickets that ask for a refund of more than $500.00.")


def main():
    for name in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / name, ignore_errors=True)
    rng = Rng(SEED)
    rows = ticket_rows(rng)
    days = []
    day = dt.date(2026, 11, 2)
    while len(days) < 20:
        if day.weekday() < 5:
            days.append(day)
        day += dt.timedelta(days=1)
    for n, row in enumerate(rows):
        when = days[n // 3]
        text = render_ticket(rng, row, when, n)
        write(HERE / "repo" / "inbox" / f"{when:%Y-%m-%d}" / f"{row['id']}.txt", text)
    table = ["| Queue | Areas (and their other names) |", "| --- | --- |"]
    for queue, items in AREAS.items():
        table.append(f"| `{queue}` | " + "; ".join(f"{a} ({', '.join(al)})" for a, al in items) + " |")
    write(HERE / "repo" / "TRIAGE.md", RUBRIC.format(table="\n".join(table)))

    queues = {r["id"]: r["queue"] for r in rows}
    refunds = [r["id"] for r in rows if r["refund"] is not None and r["refund"] > 50000]
    answer = {"queues": queues, "refunds_over_500": refunds}

    def dump(data):
        return json.dumps(data, indent=2) + "\n"

    write(HERE / "solution" / "TRIAGE.json", dump(answer))
    write(HERE / "facts.py", '"""The expected queue of each ticket and the refund list, written by generate.py."""\n'
          "QUEUES = " + json.dumps(queues, indent=4) + "\nREFUNDS = " + json.dumps(refunds, indent=4) + "\n")

    def variant(folder, data, expect=None):
        write(HERE / folder / "TRIAGE.json", dump(data))
        if expect:
            write(HERE / folder / "expect.txt", expect + "\n")

    ids = [r["id"] for r in rows]
    variant("right/another-order-and-capitals",
            {"refunds_over_500": list(reversed(refunds)), "queues": {i: queues[i].upper() for i in reversed(ids)}})

    swapped = dict(queues)
    a = ids[9]
    swapped[a] = "billing" if queues[a] != "billing" else "accounts"
    variant("wrong/one-ticket-in-the-wrong-queue", dict(answer, queues=swapped), f"{a} is {swapped[a]}, expected {queues[a]}")
    exact = [r["id"] for r in rows if r["refund"] == 50000][0]
    variant("wrong/a-refund-of-exactly-500-listed", dict(answer, refunds_over_500=refunds + [exact]), f"{exact} should not be listed")
    variant("wrong/a-ticket-listed-twice-in-the-refunds", dict(answer, refunds_over_500=refunds + [refunds[0]]),
            f"{refunds[0]} is listed more than once")
    credit = [r["id"] for r in rows if r.get("credit")][0]
    variant("wrong/a-credit-counted-as-a-refund", dict(answer, refunds_over_500=refunds + [credit]), f"{credit} should not be listed")
    sec = [r for r in rows if r["security_symptom"] and r["area_queue"] != "security"][0]
    by_area = dict(queues)
    by_area[sec["id"]] = sec["area_queue"]
    variant("wrong/security-symptom-sent-to-its-area", dict(answer, queues=by_area),
            f"{sec['id']} is {sec['area_queue']}, expected security")
    variant("wrong/a-refund-left-out", dict(answer, refunds_over_500=refunds[1:]), f"missing {refunds[0]}")
    variant("wrong/a-ticket-left-out", dict(answer, queues={k: v for k, v in queues.items() if k != ids[30]}),
            f"missing {ids[30]}")
    variant("wrong/a-queue-that-does-not-exist", dict(answer, queues=dict(queues, **{ids[2]: "support"})),
            f"{ids[2]} is support")

    (HERE / "task.json").write_text(json.dumps({"class": "operations", "revision": 1, "brief": BRIEF}, indent=2) + "\n",
                                     encoding="utf-8")


if __name__ == "__main__":
    main()
