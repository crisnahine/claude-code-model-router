# The keys of config v2

Every key that a job on v2 reads. Each is needed unless it says "switch" or "optional", and a file that holds another one is refused. A name in angle brackets is data: there is one key for each name that the v1 settings in force have, and the object that holds them is needed too. "From" is the v1 section and key.

The types are those of the readers in `confkit/v2.py`. "Pence", "basis points" and "bytes" are whole numbers.

## rates

| Key | Type | From |
| :-- | :-- | :-- |
| `pricing.currency` | text | `[pricing] currency` |
| `pricing.base_charge_pence` | pence | `[pricing] base-charge` |
| `pricing.minimum_charge_pence` | pence | `[pricing] minimum-charge` |
| `pricing.maximum_charge_pence` | pence, or unlimited | `[pricing] maximum-charge` |
| `pricing.per_kg` | decimal, in pounds | `[pricing] per-kg` |
| `pricing.weight_step_kg` | decimal | `[pricing] weight-step` |
| `pricing.fuel_surcharge_bp` | basis points | `[pricing] fuel-surcharge` |
| `pricing.rounding` | text, `up` or `nearest` | `[pricing] rounding` |
| `volumetric` | switch | `[volumetric]` |
| `volumetric.divisor` | whole number | `[volumetric] divisor` |
| `zones.<zone>` | decimal | `[zones]` |
| `extras_pence.<extra>` | pence | `[extras]` |
| `accounts_bp.<account>` | basis points | `[accounts]` |

## sorting

| Key | Type | From |
| :-- | :-- | :-- |
| `belt.default_chute` | whole number | `[belt] default-chute` |
| `belt.overflow_chute` | whole number | `[belt] overflow-chute` |
| `belt.wave` | duration | `[belt] wave` |
| `belt.changeover` | duration | `[belt] changeover` |
| `capacity.<chute>` | whole number, or unlimited | `[capacity]` |
| `rules` | array of objects | `[rule.*]` |
| `rules[].chute` | whole number | `chute` |
| `rules[].zones` | array of texts, optional: absent for any zone | `zones` |
| `rules[].services` | array of texts, optional: absent for any service | `services` |
| `rules[].min_kg` | decimal, optional | `min-kg` |
| `rules[].max_kg` | decimal, optional | `max-kg` |

## notices

| Key | Type | From |
| :-- | :-- | :-- |
| `http.timeout` | duration | `[http] timeout` |
| `http.user_agent` | text | `[http] user-agent` |
| `mail.host` | text | `[mail] host` |
| `mail.port` | whole number | `[mail] port` |
| `mail.from` | text | `[mail] from` |
| `mail.password` | text | `[mail] password` |
| `sms` | switch | `[sms]` |
| `sms.sender` | text | `[sms] sender` |
| `sms.token` | text | `[sms] token` |
| `sms.max_length` | whole number | `[sms] max-length` |
| `retry.attempts` | whole number | `[retry] attempts` |
| `retry.backoff` | duration | `[retry] backoff` |
| `retry.factor` | whole number | `[retry] factor` |
| `retry.ceiling` | duration, or unlimited | `[retry] ceiling` |
| `quiet` | switch | `[quiet]` |
| `quiet.from` | text, `HH:MM` | `[quiet] from` |
| `quiet.until` | text, `HH:MM` | `[quiet] until` |
| `subjects.<kind>` | text | `[subjects]` |
| `templates.<kind>` | text | `[templates]` |

## intake

| Key | Type | From |
| :-- | :-- | :-- |
| `limits.max_size_bytes` | bytes | `[limits] max-size` |
| `limits.max_lines` | whole number, or unlimited | `[limits] max-lines` |
| `limits.max_weight_kg` | decimal | `[limits] max-weight` |
| `limits.min_weight_kg` | decimal | `[limits] min-weight` |
| `columns` | array of texts | `[columns] order` |
| `carriers.<code>` | text | `[carriers]` |
| `repeats` | switch | `[repeats]` |
| `repeats.window` | duration | `[repeats] window` |
| `collection.cutoff` | text, `HH:MM` | `[collection] cutoff` |
| `calendar.closed` | array of texts, `YYYY-MM-DD` | `[calendar] closed` |
| `calendar.weekend` | array of texts | `[calendar] weekend` |

## retention

| Key | Type | From |
| :-- | :-- | :-- |
| `keep.<kind>` | duration, or unlimited | `[keep]` |
| `purge.grace` | duration | `[purge] grace` |
| `purge.batch` | whole number | `[purge] batch` |
| `purge.pause` | duration | `[purge] pause` |
| `purge.max_per_night` | whole number, or unlimited | `[purge] max-per-night` |
| `purge.start` | text, `HH:MM` | `[purge] start` |
| `archive` | switch | `[archive]` |
| `archive.after` | duration | `[archive] after` |
| `held_accounts` | array of texts | `[holds] accounts` |

## billing

| Key | Type | From |
| :-- | :-- | :-- |
| `invoice.prefix` | text | `[invoice] prefix` |
| `invoice.digits` | whole number | `[invoice] digits` |
| `invoice.due` | duration | `[invoice] due` |
| `invoice.smallest_pence` | pence | `[invoice] smallest` |
| `vat_bp.<rate>` | basis points | `[vat]` |
| `discounts` | array of objects, the lowest step first | `[discounts]` |
| `discounts[].from_pence` | pence | the name of the key |
| `discounts[].discount_bp` | basis points | its value |
| `late_fee` | switch | `[late-fee]` |
| `late_fee.grace` | duration | `[late-fee] grace` |
| `late_fee.period` | duration | `[late-fee] period` |
| `late_fee.fixed_pence` | pence | `[late-fee] fixed` |
| `late_fee.percent_bp` | basis points | `[late-fee] percent` |
| `late_fee.maximum_pence` | pence, or unlimited | `[late-fee] maximum` |
| `calendar.closed` | array of texts, `YYYY-MM-DD` | `[calendar] closed` |
| `calendar.weekend` | array of texts | `[calendar] weekend` |

## tracking

Moved in October.

| Key | Type |
| :-- | :-- |
| `http.timeout` | duration |
| `http.user_agent` | text |
| `http.token` | text |
| `pages.<carrier>` | text, with `{ref}` where the parcel's number goes |
| `fresh_for.<state>` | duration, or unlimited |
| `alert` | switch |
| `alert.silent_for` | duration |
| `alert.mail` | text |
