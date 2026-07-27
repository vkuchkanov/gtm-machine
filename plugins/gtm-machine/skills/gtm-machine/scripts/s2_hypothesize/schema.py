"""S2 contracts. The ApolloICP dataclass is the S2→S3 interface: it must
serialise directly into an Apollo People Search call with no human translation.

Field names mirror Apollo's API exactly. If Apollo changes, this file changes —
nothing else in S2 knows about Apollo.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

# Apollo's accepted seniority vocabulary — anything else is silently ignored
# by the API, which looks like "no results" instead of "bad filter".
VALID_SENIORITIES = {
    "owner", "founder", "c_suite", "partner", "vp", "head",
    "director", "manager", "senior", "entry", "intern",
}

# Apollo accepts only these headcount bucket strings.
VALID_HEADCOUNT = {
    "1,10", "11,20", "21,50", "51,100", "101,200", "201,500",
    "501,1000", "1001,2000", "2001,5000", "5001,10000", "10001,",
}

ICP_MIN, ICP_MAX = 100, 2000  # eval band: too narrow = untestable, too broad = unfocused


@dataclass
class ApolloICP:
    person_titles: list[str] = field(default_factory=list)
    person_seniorities: list[str] = field(default_factory=list)
    person_locations: list[str] = field(default_factory=list)
    organization_num_employees_ranges: list[str] = field(default_factory=list)
    organization_locations: list[str] = field(default_factory=list)
    organization_naics_codes: list[str] = field(default_factory=list)
    organization_sic_codes: list[str] = field(default_factory=list)
    q_organization_keyword_tags: list[str] = field(default_factory=list)
    currently_using_any_of_technology_uids: list[str] = field(default_factory=list)

    def to_apollo_params(self) -> dict:
        """Drop empties — Apollo treats an empty array as a real (impossible) filter."""
        return {k: v for k, v in asdict(self).items() if v}

    def validate(self) -> list[str]:
        errs = []
        bad_sen = set(self.person_seniorities) - VALID_SENIORITIES
        if bad_sen:
            errs.append(f"invalid seniorities {sorted(bad_sen)} — Apollo will ignore these silently")
        bad_hc = set(self.organization_num_employees_ranges) - VALID_HEADCOUNT
        if bad_hc:
            errs.append(f"invalid headcount buckets {sorted(bad_hc)}")
        if not self.person_titles and not self.person_seniorities:
            errs.append("no person filter — search will be unusably broad")
        if not any([self.organization_naics_codes, self.organization_sic_codes,
                    self.q_organization_keyword_tags, self.organization_locations]):
            errs.append("no company filter — search will not be industry-scoped")
        return errs


@dataclass
class Persona:
    name: str              # e.g. "Commercial owner at an independent property"
    titles: list[str]
    context: str           # what their day looks like; why they'd read a cold email
    pains: list[str]       # ranked, specific, quoted from evidence where possible
    evidence: list[str]    # signal ids backing the pains


@dataclass
class Hypothesis:
    hypothesis_id: str
    idea_id: str
    priority: int                 # 1 = test first
    persona: str
    pain: str
    angle: str                    # the message thesis, not the copy
    signal: str                   # observable trigger that makes a lead timely
    statement: str                # "ICP X with pain Y books a call when approached with angle Z"
    success_criterion: str        # falsifiable, e.g. ">=2 positive replies / 50 sends"
    icp: ApolloICP
    icp_count: int | None = None  # filled by apollo_validate
    icp_status: str = "unvalidated"   # unvalidated | ok | too_narrow | too_broad | error
    rationale: str = ""
    kill_condition: str = ""      # what result would falsify this hypothesis

    def to_row(self) -> dict:
        return {
            "hypothesis_id": self.hypothesis_id, "idea_id": self.idea_id,
            "priority": self.priority, "persona": self.persona, "pain": self.pain,
            "angle": self.angle, "signal": self.signal,
            "success_criterion": self.success_criterion,
            "icp_count": self.icp_count, "icp_status": self.icp_status,
            "apollo_params": self.icp.to_apollo_params(),
            "kill_condition": self.kill_condition,
        }
