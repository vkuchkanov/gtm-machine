"""S2 orchestration: S1 report → personas + hypotheses → Apollo-validated ICPs.

One synthesis call, then a live ICP size check. If an ICP falls outside the
100-2000 band, one repair pass asks the model to widen/narrow that ICP only —
the hypothesis itself is not regenerated, because the bet is fine, the filter isn't.
"""
from __future__ import annotations

import json
import logging
import uuid

import anthropic

from s1_validate.config import settings
from .rubric import SYSTEM, user_prompt, S2_RUBRIC_VERSION
from .schema import ApolloICP, Persona, Hypothesis
from .apollo_validate import validate_hypotheses

log = logging.getLogger("s2.agent")

REPAIR_SYSTEM = """You are fixing ONE Apollo ICP filter that returned the wrong
audience size. Keep the hypothesis and segment intent identical.
- too_broad: add precision (tighter titles, narrower geography, headcount bucket,
  NAICS/SIC code). Do NOT change who the bet is about.
- too_narrow: relax the least load-bearing filter first (usually geography, then
  headcount). Never relax the industry code — that keeps the list on-target.
Return STRICT JSON: the icp object only."""


def _parse_json(text: str) -> dict:
    s, e = text.find("{"), text.rfind("}")
    return json.loads(text[s:e + 1])


def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def repair_icp(h: Hypothesis) -> ApolloICP:
    msg = _client().messages.create(
        model=settings.synthesis_model, max_tokens=800, system=REPAIR_SYSTEM,
        messages=[{"role": "user", "content":
                   f"Hypothesis: {h.statement}\nCurrent ICP: "
                   f"{json.dumps(h.icp.to_apollo_params())}\n"
                   f"Result: {h.icp_count} people ({h.icp_status}). Fix it."}],
    )
    return ApolloICP(**_parse_json(msg.content[0].text))


def run_hypothesize(idea_id: str, idea_title: str, s1_report_md: str,
                    extra_context: str = "", validate: bool = True,
                    max_repairs: int = 1) -> dict:
    msg = _client().messages.create(
        model=settings.synthesis_model, max_tokens=4000, system=SYSTEM,
        messages=[{"role": "user",
                   "content": user_prompt(idea_title, s1_report_md, extra_context)}],
    )
    parsed = _parse_json(msg.content[0].text)
    cost = (msg.usage.input_tokens * 3 + msg.usage.output_tokens * 15) / 1e6

    personas = [Persona(**p) for p in parsed.get("personas", [])]
    hyps = []
    for i, h in enumerate(sorted(parsed.get("hypotheses", []),
                                 key=lambda x: x.get("priority", 99)), 1):
        hyps.append(Hypothesis(
            hypothesis_id=f"{idea_id}-H{i}", idea_id=idea_id,
            priority=h.get("priority", i), persona=h.get("persona", ""),
            pain=h.get("pain", ""), angle=h.get("angle", ""), signal=h.get("signal", ""),
            statement=h.get("statement", ""),
            success_criterion=h.get("success_criterion", ""),
            kill_condition=h.get("kill_condition", ""),
            rationale=h.get("rationale", ""),
            icp=ApolloICP(**h.get("icp", {})),
        ))

    failures = validate_hypotheses(hyps) if validate else []
    for _ in range(max_repairs):
        broken = [h for h in hyps if h.icp_status in ("too_broad", "too_narrow")]
        if not broken:
            break
        for h in broken:
            log.info("repairing ICP for %s (%s)", h.hypothesis_id, h.icp_status)
            h.icp = repair_icp(h)
        failures = validate_hypotheses(broken)

    return {
        "idea_id": idea_id, "idea_title": idea_title,
        "rubric_version": S2_RUBRIC_VERSION,
        "personas": personas, "hypotheses": hyps,
        "sequencing_note": parsed.get("sequencing_note", ""),
        "eval_failures": failures, "cost_usd": round(cost, 4),
    }
