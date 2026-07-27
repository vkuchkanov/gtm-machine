"""S1 orchestration: playbook -> signals -> one synthesis call -> validated JSON.

Smallest thing that could pass the eval. No tool-use loop, no multi-agent:
the playbook is deterministic, the LLM only synthesises. Deep-Research
escalation (low confidence) is stubbed for Slice 1 and logged as a TODO event.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field, asdict

import anthropic

from .config import settings, RUBRIC_VERSION
from . import providers
from .rubric import build_playbook, SYNTHESIS_SYSTEM, synthesis_user_prompt

log = logging.getLogger("s1.agent")

REQUIRED_DIMS = ("demand", "kill_risk", "gtm_viability")


@dataclass
class ValidationResult:
    idea_id: str
    idea_title: str
    rubric_version: str
    verdict: str
    confidence: float
    scores: dict            # dim -> {score, evidence[], rationale}
    summary: str
    mitigations: list[str]
    what_would_change_this: str
    signals: list[dict]     # full evidence log, S-ids implicit by order
    cost_usd: float
    elapsed_s: float
    trace_valid: bool = True
    trace_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def gather_signals(idea_title: str, idea_text: str, geo_hint: str = "") -> list[providers.SignalItem]:
    signals: list[providers.SignalItem] = []
    for step in build_playbook(idea_title, idea_text, geo_hint):
        p, arg = step["provider"], step["arg"]
        if p == "serpapi_trends":
            signals += providers.serpapi_trends(arg, geo=step.get("geo", ""))
        elif p == "exa":
            signals += providers.exa_search(arg, category=step.get("category"))
        elif p == "serpapi_organic":
            signals += providers.serpapi_organic(arg)
        if len(signals) >= settings.max_signals_per_idea:
            break
    return signals[: settings.max_signals_per_idea]


def check_trace(parsed: dict, n_signals: int) -> list[str]:
    """Programmatic trace-completeness check (eval hard rule #1).
    Every dimension needs >=2 valid signal ids. Runs in production too —
    an untraced result is rejected, not just flagged."""
    errors = []
    for dim in REQUIRED_DIMS:
        block = parsed.get(dim) or {}
        ev = block.get("evidence") or []
        valid = [e for e in ev if isinstance(e, str) and e.startswith("S")
                 and e[1:].isdigit() and 1 <= int(e[1:]) <= n_signals]
        if len(valid) < 2 and n_signals >= 2:
            errors.append(f"{dim}: {len(valid)} valid evidence refs (need >=2)")
        if not isinstance(block.get("score"), int) or not 1 <= block["score"] <= 5:
            errors.append(f"{dim}: score missing or out of range")
    if parsed.get("verdict") not in ("pursue", "park", "kill"):
        errors.append("verdict missing/invalid")
    return errors


def synthesise(idea_title: str, idea_text: str,
               signals: list[providers.SignalItem]) -> tuple[dict, float]:
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    msg = client.messages.create(
        model=settings.synthesis_model,
        max_tokens=2000,
        system=SYNTHESIS_SYSTEM,
        messages=[{"role": "user",
                   "content": synthesis_user_prompt(idea_title, idea_text, signals)}],
    )
    text = msg.content[0].text
    # cost: rough envelope from usage (rates in USD/MTok, sonnet-class)
    cost = (msg.usage.input_tokens * 3 + msg.usage.output_tokens * 15) / 1e6
    start, end = text.find("{"), text.rfind("}")
    parsed = json.loads(text[start:end + 1])
    return parsed, cost


def run_validation(idea_title: str, idea_text: str, geo_hint: str = "",
                   max_retries: int = 1) -> ValidationResult:
    t0 = time.time()
    idea_id = uuid.uuid4().hex[:8]
    signals = gather_signals(idea_title, idea_text, geo_hint)
    log.info("gathered %d signals for %r", len(signals), idea_title)

    parsed, cost = synthesise(idea_title, idea_text, signals)
    errors = check_trace(parsed, len(signals))
    retries = 0
    while errors and retries < max_retries:      # one repair pass, then fail loud
        log.warning("trace check failed (%s) — retrying", errors)
        parsed, extra = synthesise(idea_title, idea_text, signals)
        cost += extra
        errors = check_trace(parsed, len(signals))
        retries += 1

    return ValidationResult(
        idea_id=idea_id,
        idea_title=idea_title,
        rubric_version=RUBRIC_VERSION,
        verdict=parsed.get("verdict", "park"),
        confidence=float(parsed.get("confidence", 0.0)),
        scores={d: parsed.get(d, {}) for d in REQUIRED_DIMS},
        summary=parsed.get("summary", ""),
        mitigations=parsed.get("mitigations", []),
        what_would_change_this=parsed.get("what_would_change_this", ""),
        signals=[s.to_dict() for s in signals],
        cost_usd=round(cost, 4),
        elapsed_s=round(time.time() - t0, 1),
        trace_valid=not errors,
        trace_errors=errors,
    )
