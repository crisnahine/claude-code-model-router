---
type: regex
target: { source: file, path: FINDINGS.md }
pattern: '^(?=[\s\S]*\bpayments_charges\.descending_for_charge\b)(?=[\s\S]*\bshipping_labels\.padded_label\b)(?=[\s\S]*\bvendors_bids\.prefix_totals_bid\b)'
---
