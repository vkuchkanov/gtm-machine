# Operations — system of record, autonomy, economics

## Transparency principle

The founder must be able to audit every verdict, score, lead, and send
without asking. Default store: one Drive folder per idea (teardown Doc,
hypothesis pack, campaign copy) + sheets. If a decision isn't traceable to
recorded evidence with a timestamp, it didn't happen properly.

## Sheet schemas

**ideas**: idea_id · title · source (founder/engine-suggested) · status ·
verdict · demand · kill_risk · gtm_viability · confidence · rubric_version ·
evidence_report link · notes · created_at

**hypotheses**: hypothesis_id · idea_id · priority · status · persona · pain ·
angle · signal · success_criterion · kill_condition · icp_count · icp_status ·
apollo_params (JSON) · created_at

**leads**: lead_id · hypothesis_id · person fields · domain · email +
email_status · fit_score · fit_reason · scan evidence · status
(new/verify/queued/sent/replied/bounced/opted_out/excluded_*)

**sequences**: sequence_id · hypothesis_id · step_no · day_offset ·
thread_behaviour · variant_id · purpose · approval=REQUIRED per batch

**lead_state** (only mutable table): lead_id · sequence_id · state
(queued/active/deferred/exited) · current_step · next_action_at ·
paused_until · exit_reason · suppression_scope

**sends** (immutable): send_id · lead_id · step_no · variant · thread_id ·
provider_message_id · sent_at · delivery_status · rendered_words ·
lint_status · scan_evidence · approved_by · approved_at

**replies** (immutable): reply_id · lead_id · attributed_step_no ·
touches_before_reply · received_at · latency · reply_class ·
reply_sentiment · classifier_confidence · classifier_method · action_taken ·
snippet

Plus an **events** audit log of every state transition (actor, inputs,
outputs, cost). Test data is flagged `is_test=TRUE` and excluded from all
metrics — a self-send prototype must never contaminate a campaign's numbers.

## Autonomy ladder

S1 validate, S2 hypothesize: fully autonomous (reversible, read-only).
S3 sourcing: one-click approval (spends credits). S4 drafts: autonomous
(nothing leaves). S5 send: per-batch human approval, always, no standing
permissions. Reminders for due touches go to the founder; the system waits.

## Economics envelope (2026 baselines; re-check prices)

Per idea validated: ~$1–4 (LLM synthesis + search APIs). Per 50-lead
campaign: 50 Apollo enrichment credits + negligible token cost. Route
extraction/classification to a small model, synthesis/copy to a mid-tier
model; escalate only on failed evals. Fixed: Apollo plan, optionally
SerpAPI/Exa/Firecrawl tiers. Worst case well under $150/mo for a solo
founder testing 2–6 ideas.

## Known platform quirks (save yourself the rediscovery)

- Google Drive connectors are often create-only: "updating" a sheet means
  writing v2 and superseding v1 — or use the Sheets API directly from code
  for row appends and the kill-switch cell.
- Markdown→Doc conversion mangles emoji and bold inside table cells; keep
  Doc-bound markdown plain there.
- Apollo emailer appends the account's signature to API sends (UI setting to
  disable; no API for it). Check the returned body_html for the signature
  block to verify what actually shipped.
- Apollo bulk enrichment: 10 people/request maximum; payloads ~6KB/person —
  keep them out of LLM context.
- Gmail-type connectors are frequently read/draft-only: the send path
  belongs to the emailer platform or a direct API from code.

## The compounding asset

Record angle × ICP × outcome for every campaign. That dataset — what
actually converted for whom — is the one thing a foundation model cannot
replicate and the defensible core of the whole practice. Instrument it from
campaign one, not after product-market fit.
