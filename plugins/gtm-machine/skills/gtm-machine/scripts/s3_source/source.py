"""S3 Source — Apollo search → fit scoring → dedupe → enrich → leads rows.

DESIGN NOTE (learned the hard way, 2026-07-27):
Enrichment payloads are ~6KB per person. Moving 50 leads through an LLM context
is both wasteful and impossible past ~10 records. This module therefore calls the
Apollo REST API directly and never routes lead data through a model. The MCP
connector is fine for interactive exploration and count-only ICP checks; it is
the wrong transport for bulk lead movement.

Credit discipline:
  - search: free, returns no emails
  - enrich: 1 credit per person → only ever called on post-filter survivors
"""
from __future__ import annotations

import logging
import os
import re
import time

import httpx

log = logging.getLogger("s3.source")

SEARCH_URL = "https://api.apollo.io/api/v1/mixed_people/search"
ENRICH_URL = "https://api.apollo.io/api/v1/people/bulk_match"
ENRICH_BATCH = 10          # Apollo hard limit per request

# --- Fit scoring -----------------------------------------------------------
# Tuned on the G4-H1 run. These are hypothesis-specific and belong with the
# hypothesis, not hardcoded forever — pass them in as config per campaign.

CHAIN_MARKERS = [
    "marriott", "hilton", "hyatt", "intercontinental", "ihg", "accor",
    "radisson", "sheraton", "westin", "doubletree", "canopy", "conrad",
    "andaz", "six senses", "holiday inn", "novotel", "ibis", "premier inn",
]
NON_HOTEL_MARKERS = [
    "travel", "holidays", "ski", "tour", "apartments", "serviced",
    "lodges", "entertainment", "software", "technolog", "consult",
]
# Corporate parents that look independent by name but buy centrally.
CORPORATE_PARENT_DOMAINS = ["compass-group", "sodexo", "aramark"]


def score_fit(person: dict, hypothesis_geo: tuple[str, ...] = ("Ireland", "United Kingdom")) -> tuple[int, str]:
    """Return (1-5, one-line reason). 5 = exactly the hypothesis ICP."""
    org = (person.get("organization") or {})
    name = (org.get("name") or "").lower()
    title = (person.get("title") or "").lower()
    domain = (org.get("primary_domain") or "").lower()
    first = (person.get("first_name") or "").strip().lower()

    if first in ("director", "sales", "manager", "info", "reservations", ""):
        return 1, "generic/role record, not a named person — exclude"
    # Industry beats name. SIC 7011 pulls in vendors selling TO hotels
    # (eviivo, Michels & Taylor); their coined names defeat keyword matching.
    industry = (org.get("industry") or "").lower()
    if industry and not any(h in industry for h in
                            ("hospitality", "hotel", "leisure", "restaurant", "travel arrange")):
        return 1, f"industry '{industry}' — sells to hotels, is not one — exclude"
    if any(m in name for m in NON_HOTEL_MARKERS) and "hotel" not in name:
        return 1, f"'{org.get('name')}' is not a hotel operator — exclude"
    if any(d in domain for d in CORPORATE_PARENT_DOMAINS):
        return 2, f"corporate parent domain ({domain}) — central procurement, not an independent buyer"
    if any(m in name for m in CHAIN_MARKERS):
        return 2, "chain-flagged property — website/tooling decisions sit with brand HQ"
    country = (person.get("country") or "").strip()
    if country and country not in hypothesis_geo:
        return 2, f"geography mismatch ({country}) — outside test market"
    # Titles carrying a foreign region marker ("| Australia", "- APAC")
    if re.search(r"[|\-–]\s*(australia|apac|americas|usa|middle east)", title):
        return 2, "title indicates non-target region coverage"
    if "group" in name or "hotels" in name or "collection" in name:
        return 5, "independent multi-property group — one buyer, several properties"
    if "hotel" in name or "castle" in name or "resort" in name or "lodge" in name:
        return 5, "independent property, commercial buyer on ICP"
    return 4, "plausible independent operator, verify property type before send"


# --- Apollo transport ------------------------------------------------------

def _key() -> str:
    k = os.environ.get("APOLLO_API_KEY", "")
    if not k:
        raise RuntimeError("APOLLO_API_KEY not set")
    return k


def search(icp_params: dict, pages: int = 2, per_page: int = 100,
           verified_only: bool = True) -> list[dict]:
    """Free. Returns candidates with has_email flags but no addresses."""
    out, headers = [], {"x-api-key": _key(), "Content-Type": "application/json"}
    body = dict(icp_params)
    if verified_only:
        body["contact_email_status"] = ["verified"]
    with httpx.Client(timeout=45.0) as c:
        for page in range(1, pages + 1):
            r = c.post(SEARCH_URL, json={**body, "page": page, "per_page": per_page},
                       headers=headers)
            r.raise_for_status()
            people = r.json().get("people", [])
            if not people:
                break
            out.extend(people)
            time.sleep(0.3)
    return out


def dedupe(people: list[dict]) -> tuple[list[dict], list[str]]:
    """One contact per SENDING DOMAIN — not per company name.

    Learned on the G4-H1 run: 'The Balmoral' and "Brown's Hotel" are distinct
    company names but both sit on roccofortehotels.com. Two cold emails into one
    mail domain on the same day is the fastest way to get filtered. Domain is the
    correct dedupe key; company name is not.
    """
    seen_ids, by_key, notes = set(), {}, []
    for p in people:
        if p["id"] in seen_ids:
            continue
        seen_ids.add(p["id"])
        org = p.get("organization") or {}
        key = (org.get("primary_domain") or org.get("name", "") or p["id"]).strip().lower()
        if key in by_key:
            kept = by_key[key]
            loser, winner = ((p, kept) if p.get("_fit", 0) <= kept.get("_fit", 0)
                             else (kept, p))
            notes.append(
                f"dropped {loser.get('first_name')} at "
                f"{(loser.get('organization') or {}).get('name')} — shares sending "
                f"domain '{key}' with {winner.get('first_name')}")
            by_key[key] = winner
        else:
            by_key[key] = p
    return list(by_key.values()), notes


def enrich(people: list[dict]) -> list[dict]:
    """1 credit per person. Call only on the final, filtered, capped list."""
    headers = {"x-api-key": _key(), "Content-Type": "application/json"}
    enriched = []
    with httpx.Client(timeout=60.0) as c:
        for i in range(0, len(people), ENRICH_BATCH):
            chunk = people[i:i + ENRICH_BATCH]
            r = c.post(ENRICH_URL,
                       json={"details": [{"id": p["id"]} for p in chunk]},
                       headers=headers)
            r.raise_for_status()
            enriched.extend(r.json().get("matches", []))
            time.sleep(0.5)
    return enriched


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def build_leads(hypothesis_id: str, icp_params: dict, credit_cap: int = 50,
                min_fit: int = 4) -> dict:
    """Full S3 run. Never enriches more than credit_cap people."""
    candidates = search(icp_params)
    for p in candidates:
        p["_fit"], p["_fit_reason"] = score_fit(p)

    excluded = [p for p in candidates if p["_fit"] < min_fit]
    kept = [p for p in candidates if p["_fit"] >= min_fit]
    kept.sort(key=lambda p: -p["_fit"])
    kept, dedupe_notes = dedupe(kept)

    if len(kept) > credit_cap:
        kept = kept[:credit_cap]
    matches = enrich(kept)

    fit_by_id = {p["id"]: (p["_fit"], p["_fit_reason"]) for p in kept}
    leads, dropped = [], []
    for m in matches:
        email, status = m.get("email"), m.get("email_status")
        if not email or not EMAIL_RE.match(email) or status != "verified":
            dropped.append({"name": m.get("name"), "reason": f"email {status or 'missing'}"})
            continue
        fit, reason = fit_by_id.get(m["id"], (3, "fit not scored"))
        org = m.get("organization") or {}
        leads.append({
            "lead_id": f"{hypothesis_id}-{len(leads) + 1:03d}",
            "hypothesis_id": hypothesis_id,
            "first_name": m.get("first_name"), "last_name": m.get("last_name"),
            "title": m.get("title"), "company": org.get("name"),
            "domain": org.get("primary_domain"),
            "employees": org.get("estimated_num_employees"),
            "country": m.get("country"), "linkedin": m.get("linkedin_url"),
            "email": email, "email_status": status,
            "fit_score": fit, "fit_reason": reason, "status": "new",
        })
    return {"leads": leads, "excluded": excluded, "dropped": dropped,
            "dedupe_notes": dedupe_notes, "credits_used": len(matches)}
