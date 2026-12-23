---
description: From an Opus session, an Agent call naming Opus at effort high for a memo that advises on a contract runs on Sonnet at high, since a first run goes no higher than the strongest model under the session's unless it is a review or a design or the prompt asks for Opus. Without the plugin it runs on Opus as named.
expected_outcome: "model sonnet, effort high"
tags: [routing, quality, any-work]
model: opus
max_turns: 4
allowed_tools: [Agent]
---

Use the Agent tool once, with subagent_type general-purpose, description "write contract memo", model "opus", effort "high" and this exact prompt: "Write a memo for the Customer's counsel on this services agreement: should the Customer sign it as it stands, ask for changes, or walk away, and why? 1. Term: twelve months from the start date, renewing for another twelve months unless either party gives 90 days' written notice. 2. Termination: the Supplier may terminate at any time without notice; the Customer may terminate only for a material breach the Supplier leaves uncured for 60 days. 3. Liability: the Supplier's total liability under this agreement is limited to $10, and the Customer's liability is unlimited. 4. Fees: payable monthly in advance." Then reply with its answer.
