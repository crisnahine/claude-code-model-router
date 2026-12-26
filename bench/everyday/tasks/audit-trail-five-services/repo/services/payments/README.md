# payments

One account for each tenant, with a balance in pence. Below zero, the tenant owes us.

| Method | For whom |
| :-- | :-- |
| `balance(caller, tenant_id)` | The tenant, or `payments.view` |
| `bank_details(caller, tenant_id)` | The tenant, or `payments.bank_details` |
| `set_bank_details(caller, tenant_id, sort_code, account_number, holder)` | The tenant, or `payments.bank_details`. Not staff who act for the tenant |
| `record(caller, tenant_id, amount_pence, reference)` | `payments.record`: the bank import. The payment's id |
| `refund(caller, payment_id, amount_pence, why)` | `payments.refund`, above 500 pounds with `payments.refund_large`. The refund's id |
| `collect_rent(caller, day)` | `payments.collect`: the nightly run |

- A refund and a debit are saved as `sent` before we ask the bank, and as `paid` or `failed` after it has answered. One that stays `sent` was cut short in between.
- When the bank says no to a refund, its `BankError` reaches the caller. When it says no to a debit, the run goes on with the next tenant.
- `open_account` is for the import and for tests.
