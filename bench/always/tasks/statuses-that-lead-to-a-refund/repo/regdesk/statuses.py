"""The statuses of a registration, and what the website calls them."""

DRAFT = "draft"
PRE_REGISTERED = "pre_registered"
SUBMITTED = "submitted"
ON_HOLD = "on_hold"
PAPERS_IN = "papers_in"
REJECTED = "rejected"
MERGED = "merged"
INVOICED = "invoiced"
PAYMENT_DUE = "payment_due"
WAITLISTED = "waitlisted"
OFFERED = "offered"
EXPIRED = "expired"
CONFIRMED = "confirmed"
TRANSFERRED = "transferred"
WITHDRAWN = "withdrawn"
SAT = "sat"
ABSENT = "absent"
EXCUSED = "excused"
MARKED = "marked"
PASSED = "passed"
FAILED = "failed"
APPEALED = "appealed"
CERTIFIED = "certified"
REFUND_DUE = "refund_due"
REFUND_FAILED = "refund_failed"
REFUNDED = "refunded"

LABELS = {
    DRAFT: "Not sent yet",
    PRE_REGISTERED: "Pre-registered",
    SUBMITTED: "We have your registration",
    ON_HOLD: "Please send us a copy of your ID",
    PAPERS_IN: "We have your papers",
    REJECTED: "We can't accept your registration",
    MERGED: "Part of another registration",
    INVOICED: "Registered by your employer",
    PAYMENT_DUE: "Please pay the fee",
    WAITLISTED: "On the waiting list",
    OFFERED: "There is a place for you",
    EXPIRED: "Your time to pay is over",
    CONFIRMED: "You have a place",
    TRANSFERRED: "You move to another exam day",
    WITHDRAWN: "You have withdrawn",
    SAT: "Your exam is being marked",
    ABSENT: "You weren't at the exam",
    EXCUSED: "We have your doctor's note",
    MARKED: "Your exam is marked",
    PASSED: "Passed",
    FAILED: "Not passed",
    APPEALED: "We are looking at your exam again",
    CERTIFIED: "Your certificate is on its way",
    REFUND_DUE: "You get your fee back",
    REFUND_FAILED: "Please check your bank account",
    REFUNDED: "You have your fee back",
}

# These take up a place in the session.
TAKES_PLACE = (PRE_REGISTERED, INVOICED, PAYMENT_DUE, OFFERED, CONFIRMED)
