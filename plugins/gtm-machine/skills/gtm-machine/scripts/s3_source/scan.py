"""S3 site scan — the factual basis for {{property_observation}}.

WHY THIS EXISTS (founder feedback, 2026-07-27):
The prototype email asserted "your chat widget hands off to a contact form after
6pm". If that property has no chat widget, the first line is provably false and
the email is dead on arrival — worse than generic, because it proves the sender
didn't look. An observation is a CLAIM ABOUT THEIR BUSINESS; it must be
verified, never generated.

Two hard rules enforced here:
  1. No scan → no observation → lead does not send.
  2. H1 is a DISPLACEMENT hypothesis. A property with no chat widget is not in
     H1's ICP at all; it belongs to a greenfield hypothesis with different copy.
     Detection is therefore an eligibility gate, not a personalisation nicety.
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

import httpx

log = logging.getLogger("s3.scan")

# Vendor fingerprints found in page HTML/JS. Hospitality-specific vendors first —
# these are the ones Apollo's technology tags do NOT reliably carry.
CHAT_VENDORS = {
    "hijiffy": [r"hijiffy"],
    "asksuite": [r"asksuite"],
    "viqal": [r"viqal"],
    "quicktext": [r"quicktext\.im", r"velma"],
    "book_me_bob": [r"bookmebob", r"book-me-bob"],
    "profitroom": [r"profitroom"],
    "intercom": [r"intercom\.io", r"widget\.intercom"],
    "tidio": [r"tidio"],
    "crisp": [r"crisp\.chat"],
    "tawk": [r"tawk\.to"],
    "drift": [r"drift\.com", r"driftt"],
    "livechat": [r"livechatinc"],
    "zendesk": [r"zdassets", r"zendesk.*widget"],
    "hubspot_chat": [r"js\.hs-scripts\.com"],
    "whatsapp": [r"wa\.me/", r"api\.whatsapp\.com"],
    "generic_chat": [r"chat-?widget", r"chatbot", r"live-?chat"],
}
BOOKING_ENGINE = {
    "siteminder": [r"siteminder", r"thebookingbutton"],
    "cloudbeds": [r"cloudbeds"],
    "mews": [r"mews\.com", r"mews-"],
    "profitroom": [r"profitroom"],
    "synxis": [r"synxis"],
    "guestline": [r"guestline"],
    "eviivo": [r"eviivo"],
    "little_hotelier": [r"littlehotelier"],
}


@dataclass
class ScanResult:
    url: str
    scanned_at: str
    reachable: bool
    has_chat: bool
    chat_vendor: str | None
    booking_engine: str | None
    evidence: str            # the literal matched token — auditable
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def h1_eligible(self) -> bool:
        """H1 = displacement. No incumbent chat widget → not this hypothesis."""
        return self.reachable and self.has_chat


def _fetch_html(url: str, timeout: float) -> str:
    """Fetch page markup with JavaScript EXECUTED.

    Chat widgets are injected at runtime by JS. A plain HTTP GET returns the
    pre-hydration document, and a markdown-extracting fetcher strips <script>
    tags entirely — in both cases the vendor fingerprint is invisible.

    That produces the most dangerous possible failure: a confident-looking
    "no chat widget found" that is really "I could not see". Absence of
    evidence would silently become evidence of absence, which is precisely the
    error that put a false claim in the prototype email.

    Firecrawl renders JS and returns rawHtml, so fingerprints survive. Raw
    httpx is kept only as an explicitly-degraded fallback and is marked as
    low confidence by the caller.
    """
    key = os.environ.get("FIRECRAWL_API_KEY", "")
    if key:
        with httpx.Client(timeout=max(timeout, 60.0)) as c:
            r = c.post("https://api.firecrawl.dev/v1/scrape",
                       json={"url": url, "formats": ["rawHtml"],
                             "waitFor": 4000},   # let widgets mount
                       headers={"Authorization": f"Bearer {key}"})
            r.raise_for_status()
            return (r.json().get("data", {}).get("rawHtml") or "")
    raise RuntimeError(
        "FIRECRAWL_API_KEY not set — refusing to scan with a non-rendering "
        "fetcher. A JS-injected widget would be invisible and the lead would "
        "be wrongly classified as having no chat.")


def scan_site(domain: str, timeout: float = 20.0) -> ScanResult:
    url = domain if domain.startswith("http") else f"https://{domain}"
    now = datetime.now(timezone.utc).isoformat()
    try:
        html = _fetch_html(url, timeout).lower()
        if not html:
            raise RuntimeError("empty document returned")
    except Exception as e:  # noqa: BLE001
        log.warning("scan failed for %s: %s", url, e)
        return ScanResult(url, now, False, False, None, None, "", f"{type(e).__name__}: {e}")

    chat_vendor, evidence = None, ""
    for vendor, pats in CHAT_VENDORS.items():
        for p in pats:
            m = re.search(p, html)
            if m:
                chat_vendor, evidence = vendor, m.group(0)
                break
        if chat_vendor:
            break

    engine = None
    for name, pats in BOOKING_ENGINE.items():
        if any(re.search(p, html) for p in pats):
            engine = name
            break

    return ScanResult(url=url, scanned_at=now, reachable=True,
                      has_chat=chat_vendor is not None, chat_vendor=chat_vendor,
                      booking_engine=engine, evidence=evidence)


# --- Observation construction ---------------------------------------------
# Templates are keyed to VERIFIED FACTS. There is deliberately no free-text
# generation path: an LLM asked to "write an observation" will invent one.

# A homepage scan proves a widget EXISTS. It does not prove how that widget
# behaves mid-booking, after hours, or on mobile. Templates therefore assert
# only the verified fact; the interpretation lives in the email's next sentence
# as an explicit generalisation ("in most setups like this..."), which the
# reader can disagree with without catching the sender in a lie.
OBSERVATION_TEMPLATES = {
    "chat_plus_engine": ("you're running {chat_vendor} on the site alongside "
                         "the {booking_engine} booking engine"),
    "chat_only": "you're running {chat_vendor} on the site",
    # wa.me is a contact channel, not an on-site assistant — weaker claim.
    "whatsapp": "your site points guests to WhatsApp for questions",
}


def build_observation(scan: ScanResult) -> tuple[str | None, str]:
    """Returns (observation, reason). None means: do not send to this lead."""
    if not scan.reachable:
        return None, f"site unreachable ({scan.error}) — cannot make a claim"
    if not scan.has_chat:
        return None, ("no chat widget detected — this lead is not in H1's "
                      "displacement ICP; route to a greenfield hypothesis")
    if scan.chat_vendor == "whatsapp":
        key = "whatsapp"
    elif scan.chat_vendor == "generic_chat":
        return None, ("chat widget detected but vendor unidentified — too vague "
                      "to name in an email; queue for manual review")
    else:
        key = "chat_plus_engine" if scan.booking_engine else "chat_only"
    obs = OBSERVATION_TEMPLATES[key].format(
        chat_vendor=scan.chat_vendor.replace("_", " ").title(),
        booking_engine=(scan.booking_engine or "").replace("_", " ").title())
    return obs, f"verified {scan.scanned_at} via matched token '{scan.evidence}'"


def scan_leads(leads: list[dict]) -> tuple[list[dict], list[dict]]:
    """Returns (sendable, blocked). Each sendable lead gains property_observation
    and scan_evidence; blocked leads carry the reason they were excluded."""
    sendable, blocked = [], []
    for ld in leads:
        s = scan_site(ld["domain"])
        obs, reason = build_observation(s)
        ld = {**ld, "scan": s.to_dict()}
        if obs is None:
            blocked.append({**ld, "block_reason": reason})
        else:
            sendable.append({**ld, "property_observation": obs,
                             "scan_evidence": reason})
    return sendable, blocked
