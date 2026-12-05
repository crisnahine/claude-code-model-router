# Moving off legacy_log

legacy_log is deprecated. Every package now logs through obs.log: one event name and its fields per call, so the
log pipeline can index fields without parsing messages. This page says how each kind of legacy call is rewritten.
Follow it exactly, so that every package logs the same events the same way.

## The logger

    import legacy_log
    LOG = legacy_log.get(__name__)

becomes

    from obs import log
    LOG = log.get(__name__)

Keep the name LOG and the name passed to get. A module that imports LOG from another module keeps that import, makes
no logger of its own, and logs under the imported logger's name. A call to legacy_log.emit or legacy_log.audit that
goes through no logger goes through the module's LOG. However legacy_log was imported (import legacy_log, import
legacy_log as something, from legacy_log import ...), no module in the six packages imports it when you are done.
Leave legacy_log.py where it is.

## Levels

| legacy level | obs.log method |
| :- | :- |
| TRACE, DEBUG | debug |
| INFO, NOTICE | info |
| WARN | warning |
| ERROR, FATAL | error |

The constants legacy_log.TRACE, legacy_log.WARN and the rest are the same strings. When the level is picked at run
time (a conditional, a variable or a table of levels), keep the choice and change the values to the new names, then
call LOG.log(level, event, ...) or pick the method at run time.

## Event names and fields

A legacy message is some words followed by name=value pairs, such as
"Invoice over limit invoice_id=%s lines=%d limit=%d" % (...).

- The event name is the words before the first pair, in lower case, with each run of characters that are not
  letters or digits turned into one underscore and no underscore at either end. "Invoice over limit" gives
  invoice_over_limit, and "Payment failed:" gives payment_failed.
- Each pair becomes a keyword argument with the same name. Its value is the expression that filled the
  placeholder, passed as it is: drop str() and drop formatting such as %d or :.2f, so a number stays a number and an
  exception stays an exception.
- A pair whose value is written into the message text, such as mode=dry, passes that text as a string: mode="dry".
- A message with no pairs is all words: "nothing to scan" gives nothing_to_scan.
- It is the same whether the message is built with %, with + or with an f-string, on one line or several, and
  wherever the call sits: in a lambda, a comprehension or a method.

## Audit calls

legacy_log.audit(kind, *fields) becomes LOG.audit(kind, name=value, ...). The kind is already the event name. The
fields are positional, and this table names them in order:

| kind | fields, in order |
| :- | :- |
| credit_applied | actor, invoice_id, old_cents, new_cents |
| invoice_voided | actor, invoice_id, reason |
| price_changed | actor, sku, old_price_cents, new_price_cents |
| product_retired | actor, sku, reason |
| stock_adjusted | actor, sku, old_units, new_units |
| item_held | actor, sku, reason |
| message_suppressed | actor, message_id, reason |
| score_overridden | actor, doc_id, old_score, new_score |
| doc_dropped | actor, doc_id, reason |
| parcel_reweighed | actor, tracking, old_weight_grams, new_weight_grams |
| label_voided | actor, tracking, reason |

Fields passed through *args are named by the same table.

## Test fakes

A fake that stands in for a legacy logger in tests, such as notify/testing.py, takes the calls the code makes after
the move and keeps its query methods and what they mean: count() is the number of calls, severe() the number at
error level, and mentions(text) whether any call carried text, in its event name or a field's value.

## Nothing else changes

The same return values, and the same log calls in the same order under the same conditions. Don't change obs/ or
anything in a package's tests/ folder.

## Example

    LOG.emit(legacy_log.WARN, "Kettle too hot: kettle=%s temp=%.1f" % (kettle.name, temp))
    legacy_log.audit("kettle_reset", user, kettle.name)

becomes

    LOG.warning("kettle_too_hot", kettle=kettle.name, temp=temp)
    LOG.audit("kettle_reset", actor=user, kettle=kettle.name)

where kettle_reset's fields are actor and kettle.
