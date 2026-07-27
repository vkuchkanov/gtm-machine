"""S4 lint — programmatic gate before any copy reaches a human reviewer.

These are hard checks, not suggestions. Copy that fails does not get shown as
"ready"; it gets shown as broken. Deliverability and compliance failures are
expensive and silent — a spam-foldered campaign returns zero replies and looks
exactly like a falsified hypothesis, which would corrupt the experiment.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

MAX_WORDS = 90
MAX_SUBJECT_CHARS = 60
MAX_LINKS = 1

# Classic filter triggers. Deliberately conservative for cold B2B.
SPAM_TERMS = [
    "free", "guarantee", "guaranteed", "act now", "limited time", "click here",
    "risk-free", "no obligation", "urgent", "exclusive offer", "buy now",
    "cash", "discount", "special promotion", "winner", "congratulations",
    "100%", "best price", "cheap", "instant", "amazing", "revolutionary",
    "double your", "increase sales", "make money", "no cost", "opt in",
]
# Phrases that read as a second ask. One CTA per email — a choice is friction.
CTA_PATTERNS = [
    # An ask must reference a DURATION. "worth roughly £80k a year" is a value
    # claim, not a meeting request — the number alone is not enough.
    r"\b(\d{1,2}|ten|fifteen|twenty|thirty)\s*(-|\s)?\s*(min|minute)s?\b",
    r"\b(worth|open to|up for|fancy)\b[^.?]{0,25}\b(\d{1,2}|fifteen)\s*(-|\s)?\s*(min|minute)",
    # Require an article: "a call" is an ask, "chat tools" is a noun.
    r"\b(a|the|our|quick) (call|chat|meeting|demo)\b",
    r"\bbook a\b", r"\bschedule a\b", r"\bworth 15\b",
    r"\b(reply|respond) (to|and|if|with)\b",
]
OPT_OUT_PATTERNS = [r"reply .{0,20}stop", r"unsubscribe", r"opt out",
                    r"won'?t (?:contact|email) (?:you )?again", r"no more emails",
                    r"tell me to stop", r"say the word and i'?ll stop"]

ALLOWED_MERGE_FIELDS = {
    "first_name", "last_name", "title", "company", "domain",
    "country", "property_observation", "sender_name", "sender_title",
    "booking_link",
}
# Links injected by the sending platform (Apollo appends a signature with a
# LinkedIn link + a mailto + an image). Counted against the link budget because
# the recipient's spam filter counts them, whoever added them.
PLATFORM_SIGNATURE_LINKS = 2
# Fields that assert something about the RECIPIENT'S business. Each must be
# backed by a scan record — an unverifiable claim about their site is worse
# than no personalisation, because being wrong proves you never looked.
CLAIM_FIELDS = {"property_observation"}
MERGE_RE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


@dataclass
class LintResult:
    variant: str
    word_count: int
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors


def _words(body: str) -> int:
    stripped = MERGE_RE.sub("x", body)          # merge field ≈ one word
    return len(re.findall(r"\b[\w'’-]+\b", stripped))


def lint_email(variant: str, subject: str, body: str,
               require_opt_out: bool = True) -> LintResult:
    r = LintResult(variant=variant, word_count=_words(body))
    low = f"{subject}\n{body}".lower()

    if r.word_count > MAX_WORDS:
        r.errors.append(f"{r.word_count} words (max {MAX_WORDS})")
    if len(subject) > MAX_SUBJECT_CHARS:
        r.errors.append(f"subject {len(subject)} chars (max {MAX_SUBJECT_CHARS})")
    if subject.endswith("?") and body.count("?") > 2:
        r.warnings.append("question subject plus multiple body questions — diffuse ask")

    hits = [t for t in SPAM_TERMS if re.search(rf"\b{re.escape(t)}\b", low)]
    if hits:
        r.errors.append(f"spam trigger terms: {hits}")

    caps = [w for w in re.findall(r"\b[A-Z]{4,}\b", f"{subject} {body}")
            if w not in ("OTA", "OTAS", "PECR", "GDPR")]
    if caps:
        r.errors.append(f"all-caps words: {caps}")

    excl = (subject + body).count("!")
    if excl:
        r.errors.append(f"{excl} exclamation mark(s) — none in cold B2B")

    links = len(re.findall(r"https?://", body))
    total_links = links + PLATFORM_SIGNATURE_LINKS
    if links > MAX_LINKS:
        r.errors.append(f"{links} links in body (max {MAX_LINKS})")
    if total_links > 3:
        r.warnings.append(
            f"{total_links} links after the platform signature is appended "
            f"({links} yours + {PLATFORM_SIGNATURE_LINKS} signature) — "
            "disable the platform signature or drop the body sign-off")

    cta_hits = {p for p in CTA_PATTERNS if re.search(p, low)}
    if not cta_hits:
        r.errors.append("no CTA detected")
    # Count distinct *asks*, not distinct phrasings of one ask.
    ask_sentences = [s for s in re.split(r"[.?]\s+", body)
                     if any(re.search(p, s.lower()) for p in CTA_PATTERNS)]
    if len(ask_sentences) > 1:
        r.warnings.append(f"{len(ask_sentences)} sentences contain an ask — verify single CTA")

    if require_opt_out and not any(re.search(p, low) for p in OPT_OUT_PATTERNS):
        r.errors.append("no opt-out line — required under PECR/GDPR for cold B2B")

    bad_fields = set(MERGE_RE.findall(subject + body)) - ALLOWED_MERGE_FIELDS
    if bad_fields:
        r.errors.append(f"unresolvable merge fields: {sorted(bad_fields)}")

    if "{{property_observation}}" in body and "{{company}}" not in (subject + body):
        r.warnings.append("observation used without naming the property — may read generic")
    return r


def render(text: str, lead: dict) -> str:
    return MERGE_RE.sub(lambda m: str(lead.get(m.group(1), m.group(0))), text)


def lint_rendered(email: dict, lead: dict) -> LintResult:
    """THE GATE THAT MATTERS.

    Template linting counts each merge field as one word. In reality
    {{property_observation}} expands to a full sentence, so a 76-word template
    can render at 95 words. Caught on the first real send, 2026-07-27.
    Every lead must be linted AFTER substitution — templates passing is
    necessary, not sufficient.
    """
    r = lint_email(f"{email['variant']} → {lead.get('company', '?')}",
                   render(email["subject"], lead), render(email["body"], lead),
                   require_opt_out=not email.get("is_followup", False))
    unfilled = MERGE_RE.findall(render(email["subject"] + email["body"], lead))
    if unfilled:
        r.errors.append(f"unfilled merge fields at send time: {sorted(set(unfilled))}")

    # Evidence gate: any claim about their business needs a scan record.
    used = set(MERGE_RE.findall(email["subject"] + email["body"]))
    for f in used & CLAIM_FIELDS:
        if lead.get(f) and not lead.get("scan_evidence"):
            r.errors.append(
                f"'{f}' present without scan_evidence — unverified claim about "
                "the recipient's business; block this lead")
    return r


def lint_send_batch(emails: list[dict], leads: list[dict]) -> tuple[list[LintResult], bool]:
    """Pre-send gate: every (email, lead) pair must pass. One failure blocks
    that lead, not the campaign — drop the lead and send the rest."""
    results = [lint_rendered(e, ld) for e in emails for ld in leads]
    return results, all(r.passed for r in results)


def lint_campaign(emails: list[dict]) -> tuple[list[LintResult], bool]:
    """emails: [{variant, subject, body, is_followup?}]. Follow-ups inherit the
    opt-out from the thread, so only the first touch must carry it."""
    results = [lint_email(e["variant"], e["subject"], e["body"],
                          require_opt_out=not e.get("is_followup", False))
               for e in emails]
    return results, all(r.passed for r in results)
