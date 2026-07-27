# S5 — Send & Learn

The only irreversible stage, therefore the most gated. Emails cannot be
unsent; design every control around that fact.

## Approval — per batch, no exceptions

There is no scheduled auto-send. The scheduler PREPARES a batch (renders,
lints, records `pending_approval`) and notifies the founder; it structurally
has no send path. A fresh, explicit approval is required for every batch —
approving touch 1 grants nothing over touch 2 of the same campaign. The
approval binds to batch id + step + exact lead set + a hash of the rendered
copy; editing copy or adding a lead kills it; approvals expire after 24h
(reply state may have changed). `scripts/s5_send/gate.py` enforces all of
this and raises rather than returning falsy — run its adversarial tests after
any modification.

## Sequence (default: 3 touches for a first hypothesis test)

T1 day 0 (new thread, observation → claim → ask) · T2 +3 (same thread, one
proof point) · T3 +10 (breakup: "should I close the file?"). The breakup is
not optional — it reliably produces the highest reply rate and converts
silence into explicit noes, and silence is the most expensive outcome because
it is unclassifiable. Business days only. 5-touch versions (add a new-thread
reframe and a peer-proof touch) are for extracting from already-validated
angles, not for first tests. **Within a sequence the hypothesis is constant
and only the frame varies** — otherwise reply-by-touch confounds the
experiment. One lead, one sequence at a time; 90-day cooldown across
hypotheses.

## Reply handling — intent and sentiment are different columns

`reply_class` (INTENT — drives the metric): positive · referral ·
info_request · neutral · negative · opt_out · auto_reply · bounce. Only
`positive` counts toward the success criterion; auto_reply/bounce don't count
as replies at all. `reply_sentiment` (TONE): warm/neutral/cold/annoyed —
diagnostic for copy rewriting, NEVER counted as a reply rate. They diverge
constantly: "Looks great but we just signed with X" = warm + negative;
"send times" = cold + positive.

Deterministic regex catches opt_out, bounce, and auto_reply BEFORE any model
call — those three are too expensive to miss to leave to a model's judgment
(`scripts/s5_send/classify.py`).

Branch actions: positive → stop, alert founder, book (north-star event).
referral → stop, new lead at T1. info_request → **stop automation, founder
answers by hand** (a scheduled touch after a real question proves nobody's
reading). neutral+date → defer, requeue at date. neutral bare → continue.
negative → stop, suppress THIS hypothesis only. opt_out → stop, GLOBAL
permanent suppression. bounce → invalidate email; >3%/rolling-50 pauses the
mailbox. **negative ≠ opt_out**: "No, thanks" declines an offer; "remove me"
withdraws consent. Confusing them either burns future addressable market or
breaches consent law.

Before EVERY touch: reply-state check (never follow up after any reply),
suppression lists, mailbox-level daily cap (≤30/day across everything), one
live thread per domain, kill-switch cell.

## Attribution & records

Match inbound by sender email → lead (not thread — later touches may open new
threads). Attribute last-touch; record `touches_before_reply` so cumulative
and marginal views stay derivable. Judge the hypothesis on the cumulative
rate across the full sequence; decide sequence length from marginal replies
per touch.

Four tables: `sequences` (definition) · `lead_state` (the ONLY mutable table;
the scheduler reads it) · `sends` (immutable log) · `replies` (immutable log,
both classification columns + classifier method/confidence). Spreadsheets
suffice for one mailbox at ~30/day; a scheduler doing concurrent lead_state
updates is the trigger for a real database — spreadsheet row races
double-send silently.

## Compliance (UK/IE default; adjust per geography)

UK PECR + IE S.I. 336/2011: corporate subscribers may receive unsolicited B2B
email with sender identification + opt-out on every message; sole traders and
unincorporated partnerships are individual subscribers requiring consent —
registry-check leads below ~50 employees before sending. Legitimate-interest
basis; honour objections immediately and permanently. Flag tracking pixels
and link-wrapping as an explicit decision (deliverability + ePrivacy). Always
tell the founder this is a documented assessment, not legal advice.
