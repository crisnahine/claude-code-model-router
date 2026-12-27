"""What Tollbook raises. All of it is a BillingError, which the command line turns into one line on stderr."""


class BillingError(ValueError):
    """Something in the data keeps us from billing."""


class CatalogError(BillingError):
    """A plan, add-on, price or tax rate that the catalogue doesn't have."""


class JournalError(BillingError):
    """An account's journal breaks a rule of docs/invoice-format.md."""


class LedgerError(BillingError):
    """Postings that don't add up to zero."""
