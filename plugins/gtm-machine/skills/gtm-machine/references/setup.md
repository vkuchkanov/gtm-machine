# Setup — connectors, keys, and the first-run checklist

Walk the founder through this BEFORE starting stage work, and re-check at each
stage boundary — a missing connection discovered mid-pipeline wastes their
session. Probe everything; never assume a connector works because it appears
connected. When something is missing, explain what it unlocks, whether it
blocks the current stage, and exactly where to click. Founders at idea stage
are often non-technical: no jargon without a one-line explanation.

## What each stage needs

| Stage | Required | Optional (degrades gracefully) |
|---|---|---|
| S1 Validate | web search (built in) | Exa, SerpAPI/Trends, Firecrawl for deep dives |
| S2 Hypothesize | Apollo (count-only search — free) | — |
| S3 Source | Apollo with credits; Firecrawl (scan gate) | Companies House key (compliance) |
| S4 Write | nothing new | — |
| S5 Send | a send path (Apollo emailer or Gmail API) + Drive/Sheets for records | Calendly/Cal.com link |

Minimum viable start: **nothing** — S1 runs on built-in web search alone.
Never block a founder from validating an idea because outbound tooling isn't
set up yet. Connect as you go; each stage boundary is the natural moment.

## Apollo (S2 onward — the lead engine)

1. **Plan**: they need a paid Apollo plan (Basic or above) with credits.
   Free plans gate the search API. Check at apollo.io → Settings → Plans.
2. **Connect to Claude**: Settings → Connectors → browse/search "Apollo" →
   Connect (OAuth). If no Apollo connector is available in their surface, use
   the REST API instead: Apollo → Settings → Integrations → API → create a
   **master API key** → set `APOLLO_API_KEY` in the environment the scripts
   run in.
3. **Verify (costs nothing)**: fetch their profile with credit usage — you
   want to see the credit balance before ever spending it. Tell them the
   economics up front: *search is free, enrichment costs 1 credit per person,
   a 50-lead campaign costs 50 credits.* Get explicit consent before any
   enriching call.
4. **Mailbox (S5 only)**: Apollo → Settings → Mailboxes → link the sending
   address (OAuth to their Google/Microsoft account). Then have them
   **disable the Apollo email signature** for that mailbox (Settings → your
   mailbox → Signature) — Apollo appends it to API sends, duplicating the
   copy's sign-off and adding links that hurt deliverability. There is no API
   for this toggle; it is a one-minute UI job. Verify by creating a draft and
   checking the returned body for a signature block before the first real send.

## Google Drive / Docs / Sheets (the founder-visible record)

1. **Connect**: Settings → Connectors → Google Drive → Connect (OAuth,
   their Google account). Grant Drive scope.
2. **Verify**: list recent files (read), then create a small test file and
   read it back (write + round-trip). Do this before promising them a cockpit.
3. **Known limitation to plan around**: many Drive connectors are
   **create-only** — no cell updates or row appends. Fine for immutable
   artifacts (teardowns, copy docs, versioned sheets). For live tables
   (lead_state, the kill-switch cell) either write versioned sheets (v2
   supersedes v1) or set up the Sheets API properly:
   console.cloud.google.com → new project → enable Google Sheets API →
   create a **service account** → download its JSON key → share the
   spreadsheet with the service account's email address (it looks like
   `name@project.iam.gserviceaccount.com`). ~10 minutes, needed once,
   only when S5 sequences go live.

## Email — reading vs sending are different problems

- **Reading replies**: a Gmail/Outlook connector (Settings → Connectors →
  Gmail → OAuth) is usually **read/draft-only** — that is fine, reply
  classification only needs read.
- **Sending**: do NOT assume the mail connector can send; verify by checking
  its tool list. The reliable paths are (a) Apollo's emailer with the linked
  mailbox — the default here — or (b) the Gmail API with send scope from
  code, which requires a Google Cloud OAuth app and is the harder road. Either
  way the per-batch approval gate sits in front (see s5-send.md).
- **Warm-up reality check**: a fresh or rarely-used sending address needs
  weeks of normal use before 30 cold sends/day is safe. Ask how old and how
  active the mailbox is; if it's new, start at 10/day.

## Firecrawl (the scan gate — required before any personalised claim)

1. Sign up at firecrawl.dev → API key → set `FIRECRAWL_API_KEY`. The free
   tier comfortably covers a 50-lead scan.
2. Why it's non-negotiable: chat widgets and site tech are injected by
   JavaScript at runtime. A non-rendering fetch reports "no widget" when the
   truth is "couldn't look", and that false negative becomes a false claim in
   a cold email. The scanner refuses to run without a rendering fetcher by
   design — do not work around it.
3. Alternative: any JS-rendering scrape path (a connected browser, a
   Playwright script on the founder's machine). Same evidence requirements.

## API keys for the bundled scripts

Set in the environment where `scripts/` run:

| Key | Needed for | Where to get it |
|---|---|---|
| `ANTHROPIC_API_KEY` | S1/S2 synthesis, reply classification | console.anthropic.com |
| `APOLLO_API_KEY` | S2 count-validation, S3 sourcing | apollo.io → Settings → Integrations → API |
| `FIRECRAWL_API_KEY` | S3 site scan | firecrawl.dev |
| `EXA_API_KEY` (optional) | richer S1 signal | exa.ai |
| `SERPAPI_API_KEY` (optional) | Google Trends signal | serpapi.com |
| `COMPANIES_HOUSE_API_KEY` (optional) | UK sole-trader registry check | developer.company-information.service.gov.uk (free) |

Missing keys degrade loudly by design — a provider that can't run skips and
logs, and anything claim-bearing (the scanner) blocks rather than guesses.

## First-run verification checklist

Run these probes with the founder watching, in this order:

1. Drive: list recent files → create test file → read it back → delete-or-note.
2. Apollo: profile + credit balance (free). State the balance and the cost
   model out loud.
3. Apollo search: count-only query for any ICP (free) — confirms search access
   on their plan tier.
4. Mail: list/read most recent thread (confirms reply-reading).
5. Firecrawl: scan one known site and show the evidence token.
6. S5 dry run, later: one self-send (their own address) through the full
   gate → delivery → reply → classification loop before any real prospect
   is contacted. This catches signature, rendering, and threading surprises
   on an audience of one.

Record what's connected and what's deferred in the founder's Drive folder so
the gaps are visible, not forgotten.
