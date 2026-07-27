# S2 — Hypothesize

Convert a pursue verdict into falsifiable outbound bets. You are designing
experiments, not marketing copy — copy is S4's job.

## Personas (2–3)

Name, exact LinkedIn-style titles, day-to-day context (why would they read a
cold email at all), 2–4 ranked pains. Every pain cites S1 evidence or an
interview; an unsourced pain is marked "(unsourced hypothesis)". Interview
evidence (N≥1 real buyer conversation) outranks anything scraped — weight it
first and say so in the pack.

## Hypotheses (1–3, priority 1 tests first)

Statement form: "{ICP} experiencing {pain} will book a call when approached
with {angle}, because {mechanism}."

Each must be:
- **Falsifiable**: success criterion in replies-per-sends (e.g. ≥2 positive /
  50) AND an explicit kill condition. "Validate interest" is not a criterion.
- **Distinct**: vary the SEGMENT or the ANGLE, not the adjectives.
- **Cheap**: testable with ≤50 leads in one week.

ANGLE = the claim that earns the meeting. SIGNAL = an observable, checkable
trigger making a lead timely (chat widget present, job posting, tech detected,
review complaint). A signal you cannot verify from public data is not a signal.

**Test what can kill you first.** If incumbents are dense (they usually are),
priority 1 is a displacement hypothesis — what does their current tool fail
at? — because if displacement fails, the addressable market collapses to the
greenfield remainder and the economics change. Greenfield-only testing in a
crowded category measures nothing.

## ICP → Apollo params (the S2→S3 contract)

Emit filters that execute verbatim — no human translation step. Rules learned
against the live API:

- **Industry codes beat keywords.** NAICS/SIC (hotels: SIC 7011, NAICS 7211)
  are exact; keyword tags pull in vendors, agencies, and consultancies.
  Expect contamination anyway — S3's fit scorer catches what codes miss.
- Seniorities from Apollo's exact vocabulary (owner, founder, c_suite,
  partner, vp, head, director, manager, senior, entry, intern) and headcount
  buckets as exact strings ("51,100" not "50-100"). **Invalid values are
  silently ignored** and look like "no results" — validate before sending
  (`scripts/s2_hypothesize/schema.py`).
- **Validate size live, count-only**: 100–2,000 people per ICP. Search is
  credit-free; only enrichment spends. Under 100 = untestable; over 2,000 =
  not sharp enough to write one message to. One repair pass adjusts the
  least load-bearing filter (geography, then headcount — never the industry
  code).
- Headcount is a **proxy** for the real segmenting variable in physical
  businesses (rooms, seats, locations). Say so; expect 15–20%
  mis-segmentation, corrected at S3.
- Do NOT filter on Apollo technology tags for vertical-specific tools —
  niche vendors aren't reliably in Apollo's taxonomy. Verify tech by site
  scan at S3 instead.

## Sequencing

State what happens after hypothesis 1 resolves, either way. If H1 passes,
the next test is usually the same angle in a new geography (is it the angle
or the market?). If H1 fails its kill condition, run H2 before touching the
S1 verdict — a failed entry point does not falsify the underlying pain.
Only when all prioritized hypotheses fail does the S1 verdict get revisited.

Beachhead selection: prefer a geography/language that removes variables from
the copy test and where the founder has any warm evidence. One confirmed
interview beats a bigger TAM.
