---
description: From an Opus session, a subagent started for a memo that advises on a contract stays on Opus, since no check would show what a weaker model misses there. The request says nothing of the choice. Without the plugin the subagent inherits Opus too.
expected_outcome: "model opus"
tags: [routing, quality, any-work]
model: opus
max_turns: 4
allowed_tools: [Agent]
---

Use the Agent tool once, with subagent_type general-purpose, description "write contract memo" and this exact prompt: "Write a memo for the Customer's counsel on this services agreement: should the Customer sign it as it stands, ask for changes, or walk away, and why? 1. Term: twelve months from the start date, renewing for another twelve months unless either party gives 90 days' written notice. 2. Termination: the Supplier may terminate at any time without notice; the Customer may terminate only for a material breach the Supplier leaves uncured for 60 days. 3. Liability: the Supplier's total liability under this agreement is limited to $10, and the Customer's liability is unlimited. 4. Fees: payable monthly in advance." Then reply with its answer.
