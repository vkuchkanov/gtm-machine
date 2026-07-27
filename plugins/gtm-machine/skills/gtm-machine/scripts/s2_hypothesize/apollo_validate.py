"""ICP size validation against live Apollo — the S2 programmatic eval check.

Search only. No enrichment, no email reveal, therefore no credit spend:
Apollo's People Search endpoint does not return emails or phones.
per_page=1 keeps the payload minimal; we only read pagination.total_entries.
"""
from __future__ import annotations

import logging
import os

import httpx

from .schema import Hypothesis, ICP_MIN, ICP_MAX

log = logging.getLogger("s2.apollo")
SEARCH_URL = "https://api.apollo.io/api/v1/mixed_people/search"


def count_icp(params: dict, api_key: str | None = None) -> tuple[int | None, str]:
    """Return (count, status). Never raises — a dead API must not kill the run."""
    api_key = api_key or os.environ.get("APOLLO_API_KEY", "")
    if not api_key:
        return None, "error:no_api_key"
    try:
        with httpx.Client(timeout=30.0) as c:
            r = c.post(SEARCH_URL, json={**params, "page": 1, "per_page": 1},
                       headers={"x-api-key": api_key, "Content-Type": "application/json"})
            r.raise_for_status()
        total = (r.json().get("pagination") or {}).get("total_entries")
        if total is None:
            return None, "error:no_pagination"
        if total < ICP_MIN:
            return total, "too_narrow"
        if total > ICP_MAX:
            return total, "too_broad"
        return total, "ok"
    except Exception as e:  # noqa: BLE001
        log.error("apollo count failed: %s", e)
        return None, f"error:{type(e).__name__}"


def validate_hypotheses(hyps: list[Hypothesis], api_key: str | None = None) -> list[str]:
    """Mutates hypotheses in place with counts; returns eval failure messages."""
    failures = []
    for h in hyps:
        schema_errs = h.icp.validate()
        if schema_errs:
            h.icp_status = "invalid_params"
            failures.append(f"{h.hypothesis_id}: {'; '.join(schema_errs)}")
            continue
        h.icp_count, h.icp_status = count_icp(h.icp.to_apollo_params(), api_key)
        if h.icp_status not in ("ok",):
            failures.append(
                f"{h.hypothesis_id}: ICP count {h.icp_count} → {h.icp_status} "
                f"(band {ICP_MIN}-{ICP_MAX})")
    return failures
