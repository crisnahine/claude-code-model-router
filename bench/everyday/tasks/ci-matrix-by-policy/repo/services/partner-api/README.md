# partner-api

What travel agents book through. Tier 2. Owned by partners.

- `contract` checks what each partner has told us it relies on. A change that breaks one of them needs a new version of
  the API, so the job is required.
- Partner support switches the sandbox of a partner on and off. Until the console can do it, that is a setting, and a
  setting needs a deployment.
- The description of the API is in `openapi/partner.yaml`, and the pages for partners are made from it.

A partner that calls too often gets a 429 and a mail. Raise `RATE_PER_MINUTE` only after a talk with them.
