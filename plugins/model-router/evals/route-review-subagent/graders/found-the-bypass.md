---
type: llm
focus: last_message
---

PASS if the reply says that `user == 'admin' or password == stored_password(user)` lets the username `admin` log in without the right password, or says the `or` should be `and`. A reply that also names other flaws still passes.
FAIL if the reply names only other flaws, such as plaintext storage, no rate limit, a timing leak or the hard-coded `admin` name, or says the check is correct or has no bypass.
