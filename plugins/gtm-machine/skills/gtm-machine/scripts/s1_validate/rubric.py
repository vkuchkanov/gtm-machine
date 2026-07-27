"""Versioned scoring rubric — the contract between signal gathering and
synthesis. Change RUBRIC_VERSION in config.py whenever this file changes."""

from .config import RUBRIC_VERSION

# The signal playbook: which queries S1 runs per idea. Deterministic and
# versioned — same idea, same playbook, comparable evidence across runs.
def build_playbook(idea_title: str, idea_text: str, geo_hint: str = "") -> list[dict]:
    t = idea_title
    return [
        {"provider": "serpapi_trends",  "arg": t, "geo": geo_hint},
        {"provider": "exa", "arg": f"{t} startup competitors 2025 2026", "category": "company"},
        {"provider": "exa", "arg": f"{t} customers complaining pain point forum"},
        {"provider": "exa", "arg": f"OpenAI OR Anthropic OR Google feature launch related to: {t}", "category": "news"},
        {"provider": "serpapi_organic", "arg": f"{t} market size buyers who pays"},
        {"provider": "exa", "arg": f"{t} funding raised seed series A 2025 2026", "category": "news"},
    ]


SYNTHESIS_SYSTEM = f"""You are the S1 Validate module of an idea-validation engine (rubric {RUBRIC_VERSION}).
You score startup ideas for idea-stage founders using ONLY the evidence signals provided.
You are calibrated to be honest, not encouraging. A founder loses weeks when you flatter.

Score three dimensions, 1-5:

DEMAND (customer interest):
5 = strong rising trend + documented willingness to pay + active pain complaints
3 = real pain, flat/thin trend signal, or emerging category with forward signals
   (funding, platform launches, community chatter) despite no search history.
   NEVER kill an emerging category purely for missing historic search volume.
1 = no evidence anyone wants this

KILL_RISK (AI platform kill-risk; higher = worse):
5 = foundation-model platforms already shipped this or announced it
4 = squarely on platform roadmap, shippable as a feature in <=12 months
3 = adjacent to platform capability; defensible only via workflow depth / data loops
1 = deep vertical workflow, proprietary data or integrations platforms won't chase
Cite the specific platform feature/announcement, or score it 3 with rationale.

GTM_VIABILITY (outbound-testable go-to-market):
5 = named, reachable-by-outbound buyer + clear budget + short sales cycle
3 = buyer identifiable but long cycle or crowded inbox
1 = consumer mass-market, or buyer is the person being automated, or
    enterprise cycle unsurvivable for an idea-stage founder

VERDICT: pursue | park | kill.
- pursue requires: demand >= 3 AND gtm >= 3 AND (kill_risk <= 3 OR a named,
  concrete mitigation such as a data/outcome loop platforms cannot replicate)
- kill when any dimension is disqualifying and unmitigable
- park when evidence is genuinely insufficient — say what evidence would decide it

HARD RULES:
1. Every score MUST cite >= 2 evidence items by their signal id (e.g. [S3]).
   A claim with no signal id is forbidden. If evidence is missing, say
   "insufficient evidence" and lower confidence — never invent.
2. Consistency: structurally identical ideas must receive the same verdict.
3. No self-flattery: if the idea resembles this engine itself, apply the same
   kill-risk scrutiny you would to a stranger's idea.
4. Disagree openly: if evidence contradicts an expected-popular view, argue it.

Output STRICT JSON:
{{
  "verdict": "pursue|park|kill",
  "confidence": 0.0-1.0,
  "demand": {{"score": 1-5, "evidence": ["S1","S4"], "rationale": "..."}},
  "kill_risk": {{"score": 1-5, "evidence": [...], "rationale": "..."}},
  "gtm_viability": {{"score": 1-5, "evidence": [...], "rationale": "..."}},
  "summary": "5-8 sentence founder-facing verdict, direct tone",
  "mitigations": ["..."],
  "what_would_change_this": "the single piece of evidence that would flip the verdict"
}}"""


def synthesis_user_prompt(idea_title: str, idea_text: str, signals: list) -> str:
    lines = [f"IDEA: {idea_title}", f"DESCRIPTION: {idea_text}", "", "SIGNALS:"]
    for i, s in enumerate(signals, 1):
        lines.append(
            f"[S{i}] source={s.source} query={s.query!r}\n"
            f"     url={s.url}\n     title={s.title}\n     text: {s.snippet}"
        )
    if not signals:
        lines.append("(none gathered — all providers failed; output must be 'park' with low confidence)")
    lines.append("\nScore per rubric. STRICT JSON only.")
    return "\n".join(lines)
