# S4 — Write

Copy that earns a meeting by proving the sender looked. The variants test
different MECHANISMS, not different adjectives.

## Variant design (2–3 first-touch)

- **Observation-led**: verified fact about their business → general claim →
  ask. The purest test of "specificity earns meetings".
- **Number-led**: the economics in their units (state generic illustrations
  as generic — an unverified property-specific number invites a correction,
  not a reply).
- **Question-led**: shortest form; tests whether brevity beats substance.

Randomise assignment across leads; never assign variant by segment or the two
effects become inseparable. At n≈16/variant the answer is "does this angle
work at all", not "which variant wins" — do not compute significance.

## Non-negotiables per email

≤90 words RENDERED, subject ≤60 chars, exactly one CTA with the booking link,
opt-out line on every first touch ("If this isn't relevant, tell me and I
won't contact you again"), zero spam-trigger terms, zero exclamation marks,
≤1 body link. Sign-off appears once — if the sending platform appends its own
signature, disable it or remove the body sign-off; never both, and count the
platform's signature links against the deliverability budget.

## Lint the RENDERED email, not the template

A 76-word template renders at 95+ words when `{{property_observation}}`
expands to a sentence — template linting passes, the real email fails. Lint
every (email × lead) pair post-substitution (`scripts/s4_write/lint.py::
lint_send_batch`). One lead failing blocks that lead, not the campaign.

Claim gate: any merge field asserting something about the recipient's
business (`CLAIM_FIELDS`) requires `scan_evidence` on the lead. Present claim
+ absent evidence = blocked lead. Unfilled merge fields at send time = blocked
lead — a placeholder is not a displacement test, it's generic cold email.

## Follow-ups

Follow-up copy adds one proof point or asks permission to close the file. It
never introduces a new argument (that's a new hypothesis) and never sends
after any reply (S5's job to enforce). Lint follow-ups without the opt-out
requirement — they inherit the thread's.

## Known lint false-positive traps (already encoded)

CTA detection requires an article or a duration ("a call", "15 minutes") —
otherwise "chat tools" and "worth roughly £80k" read as asks. Value claims
with numbers are not meeting requests. If you extend the lint, add a negative
control for every new pattern.
