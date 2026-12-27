# The files in data/

`quotas-2026.json`: for each vessel its quota for each stock in kilograms, as the organisation shared it out in January.

`log-2026.jsonl`: what happened, one line each, in the order in which it was typed in. `store.py` plays it from the start each time.

    {"do": "land", "day": "2026-02-03", "vessel": "DM-12", "stock": "cod", "kg": 840, "form": "gutted"}
    {"do": "swap", "day": "2026-03-01", "giver": "DM-7", "taker": "DM-12", "stock": "cod", "kg": 500}
    {"do": "close", "stock": "ling", "day": "2026-10-31"}
