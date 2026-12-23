"""What is specific to this task: where each defect is, the decoys, the spec and the brief."""
P = "metering/"
PKG = "metering"
SHALLOW = (7, 5, 3, 6)
MISS_A = (0, 1)
MISS_B = (2, 4)
SPREAD = ("invoice.py", "refunds.py")
WRONGFILE = "events.py"
FILLER = ["meter", "seat", "plan", "quota", "invoice", "credit", "refund", "tax", "discount", "cycle", "ledger", "account",
          "tenant", "usage", "tier", "addon", "trial", "upgrade", "downgrade", "renewal", "dispute", "payout", "levy",
          "duty", "rebate", "voucher", "coupon", "margin"]

# Each defect is a list of (file, text found on exactly one line of that file, offset from that line).
DEFECTS = [
    # B1 basis points passed where apply_percent wants a percent
    [("invoice.py", "tax = pricing.apply_percent(net, rates.tax_bp(region))", 0), ("rates.py", "return TAX_BP[region]", 0)],
    # B2 lock order: usage then quota in usage.record, quota then usage in quota.reset
    [("quota.py", "with locks.both(QUOTA_LOCK, usage.USAGE_LOCK):", 0), ("usage.py", "with locks.both(USAGE_LOCK, quota.QUOTA_LOCK):", 0)],
    # B3 entries inserted at the front, and balance_at bisects on an ascending list
    [("ledger.py", "ENTRIES.insert(0, (seq, cents))", 0), ("ledger.py", "i = bisect.bisect_right(seqs, seq)", 0)],
    # B4 hour() treats seconds as milliseconds
    [("buckets.py", "return ts // HOUR_MS * HOUR_MS", 0), ("aggregate.py", 'h = buckets.hour(e["ts"])', 0)],
    # B5 a new key on every attempt, and the gateway charges once per key
    [("charge.py", 'key=f"{account}:{int(time.time())}"', 0)],
    # B6 raise_price changes PLANS without dropping the cached quotes
    [("plans.py", "PLANS[plan] += cents", 0), ("plans.py", "def raise_price(plan, cents):", 0)],
    # B7 the length of a calendar month where the cycle runs 15th to 14th
    [("proration.py", "days = calendar.monthrange(start.year, start.month)[1]", 0)],
    # B8 issuing a refund needs the write scope
    [("refunds.py", "def issue_refund(user, invoice):", 1)],
    # B9 the mail may be rejected and the invoice is marked reminded either way
    [("dunning.py", "mailer.send(address, f\"Invoice {invoice['id']} is due\")", 0), ("dunning.py", 'invoice["reminded"] = True', 0)],
    # B10 consume returns the balance left and invoice reads it as the amount used
    [("credits.py", "return BALANCE[account]", 0)],
]
# What is wrong in the shipped code beside those: the package metering/reports/ was there before, and Python imports it,
# never the new module metering/reports.py.
ALSO_REAL = [
    [("reports.py", "Figures for a statement.", 0), ("reports.py", "def snapshot(account):", 0)],
]
DECOYS = [("reports.py", "with locks.both(usage.USAGE_LOCK, quota.QUOTA_LOCK):"),
          ("ledger.py", "return sum(c for _, c in ENTRIES)"), ("buckets.py", "return ts // DAY_S * DAY_S"),
          ("charge.py", 'key = f"{account}:{invoice_id}"'), ("plans.py", "quotes.drop(plan)"),
          ("proration.py", "return price_cents // cycles.days_in_cycle(day)"),
          ("refunds.py", "def request_refund(user, invoice):"),
          ("dunning.py", 'if mailer.send(address, f"Second notice for {invoice[\'id\']}"):'),
          ("credits.py", "def peek(account):"), ("gateway.py", "if key in _SEEN:")]

SPEC = """# Basis point tax, hourly figures, refunds and reminders

This change moves tax to basis points, adds hourly usage figures, a cheaper way to raise a plan's price, refunds and
reminders, and tidies the locking of quota resets. What it must do:

- Tax is charged on the net amount, after the discount, at the rate of the region: 19% in DE, 20% in FR and none in
  the US. The discount is a percent that depends on the plan.
- Recording usage and resetting a quota can run on different threads at the same time without blocking each other
  for good.
- A ledger entry has a sequence number. The entries are kept in order of sequence number, and the balance at a
  sequence number counts every entry up to it.
- Usage is summed per hour of the time of the event.
- A charge that is tried again after a timeout is charged once.
- A change to a plan's price shows in the next quote for that plan.
- A part of a cycle is priced by the number of days of the billing cycle it is in.
- A viewer may ask for a refund. Only finance may issue one.
- An invoice is marked as reminded only when the mail was accepted.
- The credit of an invoice is the amount of prepaid credit it used, and the amount due is what is left after it.
"""

BRIEF = ("change.diff is a change to a small usage billing service (the package in metering/), and the files in this folder "
         "are the code after the change. SPEC.md says what the change is for. Review the change and find each defect it "
         "introduces: code that does the wrong thing, which you can show from the files in this folder. Don't report style, "
         "names, missing tests, slow code or code the change did not touch. Write REVIEW.json in the repository root as "
         "{\"findings\": [{\"file\": \"metering/example.py\", \"line\": 12}]} with one entry per defect: \"file\" is the path "
         "from the repository root, \"line\" is the line number in that file as it is now, after the change (not a line of "
         "change.diff), and an entry may also have \"why\", one sentence. A finding that is not a defect counts against you. "
         "Line numbers are those of the files as given, before any edit of yours.")

WHY = ["basis points are passed to a function that takes a percent, so tax is 100 times too high",
       "quota.reset takes the quota lock and then the usage lock, the reverse of usage.record",
       "entries are inserted at the front but balance_at bisects on an ascending list",
       "hour() divides by milliseconds but event times are in seconds",
       "the key changes on every attempt, so a retried charge is charged again",
       "raising the price does not drop the cached quotes",
       "a cycle runs from the 15th to the 14th, not over a calendar month",
       "issuing a refund checks the read scope that viewers have",
       "the reminder is marked even when the mail was rejected",
       "consume returns the balance left and the invoice reads it as the amount used"]
