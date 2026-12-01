# Part 04 - Matching suggestions

Extend the existing PAM bank matching (`modules/automate/bank/recon_logic.py`, `classify_logic.py`, `llm_suggest.py`) - read it first and reuse its scoring/structures.

For each unidentified credit return the top 5 ranked suggestions, each with a score and a human-readable reason, from:
- payer alias match (Part 02);
- fuzzy payer-name match against customer and contact names;
- exact single open-invoice amount match;
- one payment covering several invoices of one customer (oldest first, up to 8 invoices, tolerance from an entity setting, default Rs 1);
- partial payment against the customer's oldest open invoice;
- the customer's typical payment amounts.

Show them in the Part 03 workbench; picking one pre-fills the clear form. Suggestions never post anything - the user still confirms (and approval still applies).
Keep the subset-sum search bounded (cap combinations) so one request cannot blow up.

Tests: each rule in isolation, ranking order, tolerance boundary, the combination cap.
Manual script: suggestions for the PENTARED and SIRAM SA lines and what rank the right answer gets.
