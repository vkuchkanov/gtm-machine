# S3 — Source

Turn a validated ICP into a sendable, verified, deduplicated lead list.
Credits are the budget; claims are the liability.

## Credit discipline

Search is free and returns no emails. Enrichment costs 1 credit/person.
Therefore: search wide → filter and score → dedupe → cap → enrich ONLY the
final survivors. Never enrich then filter. Reconcile credit spend against the
cap after every run.

## Transport note (learned the hard way)

Enrichment payloads run ~6KB/person. Never route bulk lead data through an
LLM context — call the REST API from code (`scripts/s3_source/source.py`),
parse the fields you need, write rows. Interactive/MCP access is for
exploration and count-only checks.

## Fit scoring (1–5, with a one-line reason per lead)

The searches WILL be contaminated even with exact industry codes. Score on
Apollo's `industry` field first (a software vendor with SIC 7011 has industry
"computer software" — name keywords miss coined names entirely), then:

- **1, exclude**: not an operator (sells TO the segment: software, consulting,
  management companies); generic/role records ("Director Sales" as a first
  name); wrong vertical entirely.
- **2, exclude**: chain/brand-affiliated where the decision sits with HQ, not
  the local buyer; corporate-parent domains (central procurement); geography
  outside the test market; titles carrying foreign-region markers ("| APAC").
- **4**: plausible but verify one attribute before send.
- **5**: exactly the hypothesis ICP.

Record excluded leads with reasons — the exclusion list is evidence about ICP
filter quality and feeds the next iteration.

## Dedupe by sending domain, not company name

Two distinct properties of one group can share a mail domain (e.g. two hotels
both on the group's domain). Two cold emails into one domain the same morning
is how you get filtered. Key on `primary_domain`, keep the highest-fit
contact, log what was dropped and why.

## The site-scan gate (feeds S4's verified claims)

Every lead whose copy will claim something about their site gets scanned
first. Requirements:

1. **JS must execute.** Chat widgets are runtime-injected; a plain HTTP GET or
   a markdown-extracting fetcher returns the pre-hydration document and the
   fingerprint is invisible. That failure mode is dangerous because it looks
   like "no widget found" when it means "could not look" — absence of
   evidence silently becomes evidence of absence. Use a rendering scraper
   (Firecrawl `rawHtml` with a wait, or a real browser). The scanner refuses
   to run with a non-rendering fetcher (`scripts/s3_source/scan.py`).
2. **Record evidence**: vendor, the literal matched token, timestamp. This is
   what S4's lint checks for.
3. **Eligibility, not decoration.** For a displacement hypothesis, a property
   with no chat widget is not in the ICP at all — route it to a greenfield
   hypothesis with different copy. Unreachable site → blocked, no claim made.
4. **Assert only what the scan proves.** A homepage scan proves a widget
   EXISTS — not how it behaves mid-booking or after hours. The observation
   states the verified fact ("you're running {vendor} alongside {engine}");
   the interpretation goes in the email's next sentence as an explicit
   generalisation the reader can disagree with without catching the sender
   in a lie. Unidentifiable generic widgets → manual review, not a vague claim.

## Output

Human-readable leads table: name, title, company, domain, geography, verified
email + status, fit score + reason, scan evidence, status
(new/verify/excluded_*). 100% verified emails or the lead is dropped. Also
run the sole-trader/compliance check for sub-50-employee leads before any
send (`scripts/compliance/soletrader_check.py`).
