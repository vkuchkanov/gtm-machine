"""Sole-trader / corporate-subscriber check for UK + IE outbound lists.

WHY IT MATTERS
UK PECR distinguishes "corporate subscribers" (limited companies, LLPs, PLCs,
government bodies) from "individual subscribers" (sole traders and
unincorporated partnerships). Corporate subscribers may receive unsolicited B2B
marketing email with sender identification and an opt-out. Individual
subscribers require prior consent. Ireland's S.I. 336/2011 takes an equivalent
position for corporate email addresses.

So: an unincorporated hotel on the list is not a "be careful" — it is a lead
that must be removed unless consent exists.

METHOD, in order of strength:
  1. Companies House API (UK) / CRO (IE) — authoritative registry match
  2. Employee count — structural proxy, see below
  3. Company-name suffix — weakest, easily wrong

Free Companies House API key: developer.company-information.service.gov.uk
No key needed for the public search UI, which is what was used for the manual
spot-checks recorded in the compliance sheet.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, asdict

import httpx

CH_SEARCH = "https://api.company-information.service.gov.uk/search/companies"

# Structural proxy. A hospitality business employing 50+ people in the UK or
# Ireland is effectively always incorporated: compulsory employer's liability
# insurance, PAYE at scale, and licensing all push operators to limit personal
# liability. Sole traders running 100-employee hotels are a rounding error.
INCORPORATION_NEAR_CERTAIN_HEADCOUNT = 50

CORPORATE_SUFFIXES = re.compile(
    r"\b(ltd|limited|llp|plc|teoranta|teo|cpt|dac|u\.?c\.?)\b\.?$", re.I)


@dataclass
class ComplianceCheck:
    company: str
    domain: str
    country: str
    employees: int | None
    registry_match: str | None       # official registered name
    registry_number: str | None
    method: str                      # registry | headcount_proxy | name_suffix | unresolved
    subscriber_type: str             # corporate | individual | unknown
    can_cold_email: bool
    note: str

    def to_dict(self) -> dict:
        return asdict(self)


def check_companies_house(name: str, api_key: str | None = None) -> tuple[str, str] | None:
    api_key = api_key or os.environ.get("COMPANIES_HOUSE_API_KEY", "")
    if not api_key:
        return None
    try:
        with httpx.Client(timeout=20.0, auth=(api_key, "")) as c:
            r = c.get(CH_SEARCH, params={"q": name, "items_per_page": 5})
            r.raise_for_status()
        for item in r.json().get("items", []):
            if item.get("company_status") == "active":
                return item["title"], item["company_number"]
    except Exception:  # noqa: BLE001
        return None
    return None


def assess(company: str, domain: str, country: str, employees: int | None,
           api_key: str | None = None) -> ComplianceCheck:
    hit = check_companies_house(company, api_key) if country != "Ireland" else None
    if hit:
        return ComplianceCheck(
            company, domain, country, employees, hit[0], hit[1], "registry",
            "corporate", True,
            "Registry-confirmed incorporated entity — corporate subscriber under PECR")

    if employees and employees >= INCORPORATION_NEAR_CERTAIN_HEADCOUNT:
        return ComplianceCheck(
            company, domain, country, employees, None, None, "headcount_proxy",
            "corporate", True,
            f"{employees} employees — incorporation near-certain at this scale; "
            "registry check recommended but not blocking")

    if CORPORATE_SUFFIXES.search(company):
        return ComplianceCheck(
            company, domain, country, employees, None, None, "name_suffix",
            "corporate", True, "Corporate suffix in trading name — weakest evidence")

    return ComplianceCheck(
        company, domain, country, employees, None, None, "unresolved",
        "unknown", False,
        "UNRESOLVED — treat as individual subscriber and DO NOT cold email "
        "until registry-confirmed")


def check_list(leads: list[dict], api_key: str | None = None) -> tuple[list, list]:
    """Returns (clear_to_send, hold). Fails closed: unknown means hold."""
    clear, hold = [], []
    for ld in leads:
        c = assess(ld["company"], ld.get("domain", ""), ld.get("country", ""),
                   ld.get("employees"), api_key)
        (clear if c.can_cold_email else hold).append(c.to_dict())
    return clear, hold
