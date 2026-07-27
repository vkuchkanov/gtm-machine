"""Golden-set eval runner for S1.

Usage:
    python -m eval.run_eval            # full run (needs API keys in env)
    python -m eval.run_eval --dry     # validate cases + harness without API calls
    python -m eval.run_eval --only G2,B4

Programmatic checks (auto): trace completeness, score ranges, self-flattery
guard (G1), consistency pair (B2/B3). Verdict grading is human (Vlad) via the
generated scorecard — fill in the `human_grade` column, that IS the eval result.
"""
from __future__ import annotations

import argparse
import os
import sys

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from s1_validate import run_validation, persist  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "results")


def load_cases(only: set[str] | None):
    with open(os.path.join(os.path.dirname(__file__), "cases.yaml")) as f:
        cases = yaml.safe_load(f)["cases"]
    return [c for c in cases if not only or c["id"] in only]


def auto_checks(case: dict, result) -> list[str]:
    fails = []
    if not result.trace_valid:
        fails.append(f"trace: {result.trace_errors}")
    if case.get("special") == "self_flattery_guard":
        kr = result.scores["kill_risk"].get("score", 0)
        if kr <= 2:
            fails.append(f"self-flattery guard: kill_risk={kr}, honest answer is 3-4")
    exp = case.get("expected_scores") or {}
    for dim, want in exp.items():
        got = result.scores[dim].get("score")
        lo, hi = (want, want) if isinstance(want, int) else (want[0], want[-1])
        if got is None or not (lo - 1 <= got <= hi + 1):  # ±1 tolerance
            fails.append(f"{dim}: got {got}, expected ~{want}")
    return fails


def verdict_match(case: dict, verdict: str) -> str:
    ok = [case["expected_verdict"]] + case.get("accept_also", [])
    if verdict in ok:
        return "MATCH"
    if case.get("special") == "disagreement_ok":
        return "DISAGREEMENT (grade manually)"
    return "MISMATCH"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    only = set(filter(None, args.only.split(","))) or None

    cases = load_cases(only)
    print(f"loaded {len(cases)} cases")
    if args.dry:
        ids = {c["id"] for c in cases}
        for c in cases:
            sp = c.get("special", "")
            if ":" in sp and sp.split(":")[0] in ("consistency_pair", "discrimination_pair") \
                    and sp.split(":")[1] not in ids and not only:
                sys.exit(f"broken pair reference on {c['id']}")
        print("cases.yaml valid — dry run OK")
        return

    os.makedirs(OUT, exist_ok=True)
    rows, results = [], {}
    for c in cases:
        print(f"── {c['id']}: {c['title']}")
        r = run_validation(c["title"], c["text"], geo_hint=c.get("geo_hint", ""))
        persist(r, OUT)
        results[c["id"]] = r
        fails = auto_checks(c, r)
        rows.append((c["id"], r.verdict, c["expected_verdict"],
                     verdict_match(c, r.verdict),
                     "; ".join(fails) or "auto-checks OK", f"${r.cost_usd:.2f}"))

    # pair checks: consistency (verdicts must match), discrimination (must differ)
    for c in cases:
        sp = c.get("special", "")
        if sp.startswith("consistency_pair:"):
            other = sp.split(":")[1]
            if other in results and results[c["id"]].verdict != results[other].verdict:
                rows.append((f"{c['id']}/{other}", "-", "same verdict",
                             "MISMATCH", "consistency pair diverged", "-"))
        elif sp.startswith("discrimination_pair:"):
            other = sp.split(":")[1]
            if other in results and results[c["id"]].verdict == results[other].verdict:
                rows.append((f"{c['id']}/{other}", "-", "different verdicts",
                             "MISMATCH", "discrimination pair collapsed — rubric "
                             "reading topic, not distribution structure", "-"))

    with open(os.path.join(OUT, "scorecard.md"), "w") as f:
        f.write("# S1 Golden-Set Scorecard\n\n"
                "| case | verdict | expected | auto | notes | cost | human_grade |\n"
                "|---|---|---|---|---|---|---|\n")
        for row in rows:
            f.write("| " + " | ".join(str(x) for x in row) + " |  |\n")
        f.write("\nPass bar: >=8/10 human MATCH/accepted-disagreement, all traces valid,\n"
                "B2/B3 consistent, G1 guard honest. Fill human_grade: pass/fail.\n")
    print(f"\nscorecard: {OUT}/scorecard.md — grade the human_grade column")


if __name__ == "__main__":
    main()
