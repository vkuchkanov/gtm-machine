# Slice 1 — S1 Validate module

Smallest code that can pass `eval_s1_golden.md`. One deterministic signal
playbook, one synthesis call, programmatic trace enforcement, markdown report.

## Layout

```
s1_validate/
  config.py      env keys, models, caps, RUBRIC_VERSION
  providers.py   Exa / SerpAPI (trends+organic) / Firecrawl → SignalItem
  rubric.py      versioned playbook + scoring rubric (the contract)
  agent.py       gather → synthesise → check_trace → ValidationResult
  report.py      shareable markdown + json + ideas.csv (Docs/Sheets in Slice 6)
eval/
  cases.yaml     golden set v1 (10 cases, special guards encoded)
  run_eval.py    runner + auto-checks + human scorecard
```

## Run

```bash
pip install anthropic httpx pyyaml
export ANTHROPIC_API_KEY=... EXA_API_KEY=... SERPAPI_API_KEY=...   # FIRECRAWL_API_KEY optional
python -m eval.run_eval --dry          # harness sanity check, no API calls
python -m eval.run_eval --only G2,B4   # cheap smoke pair (~$0.30)
python -m eval.run_eval                # full golden set (~$1.50-3)
```

Then grade `eval/results/scorecard.md` (human_grade column). Pass bar is in
the scorecard footer. Rubric iterations capped at 3 (architecture §12) —
after that the signal playbook is wrong, not the prompt.

## Notes

- A live smoke-run of the rubric (executed in-session with web search before
  this code existed) is in `smoke_reports/` — it validated output format and
  the G4 disagreement behaviour. See those three reports for what "done"
  looks like.
- Missing provider keys degrade gracefully (signal skipped, logged) — but a
  run with zero signals forces verdict=park at low confidence by rubric rule.
- Cost per idea: ~$0.15-0.40 tokens + ~$0.03 search APIs at current pricing.
```
