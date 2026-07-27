"""S5 reply classification.

FOUNDER QUESTION (2026-07-27): "is reply_class designed for sentiment?"
Answer: no, and the distinction matters enough to split the columns.

  reply_class     = INTENT. What happens next. Drives the experiment.
  reply_sentiment = TONE. How warm the person was. Diagnostic only.

They diverge constantly, and conflating them corrupts the result:
  "Thanks so much — this looks great, but we just signed with HiJiffy!"
      sentiment positive, intent NEGATIVE (no call, competitor won)
  "send times"
      sentiment neutral/cold, intent POSITIVE (that's a booked call)

The hypothesis is falsified or supported by INTENT. Sentiment tells you whether
the angle was liked, which is useful for rewriting copy but must never be
counted as a reply rate.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

INTENT_CLASSES = [
    "positive",       # wants a call / asks to book / asks a buying question
    "referral",       # redirects to a colleague — advances, but not the same win
    "info_request",   # wants detail before committing — warm, not yet a call
    "neutral",        # acknowledgement, "not now", "circle back in Q4"
    "negative",       # explicit no / already solved / not a fit
    "opt_out",        # asked to stop — SUPPRESS PERMANENTLY
    "auto_reply",     # OOO / autoresponder — does not count as a reply at all
    "bounce",         # delivery failure
]
SENTIMENT_CLASSES = ["warm", "neutral", "cold", "annoyed"]

# Counted in the numerator of the success criterion (>=2 per 50 sends).
COUNTS_AS_POSITIVE = {"positive"}
# Explicitly excluded from reply-rate denominators and numerators alike.
NOT_A_REPLY = {"auto_reply", "bounce"}

SYSTEM = """You classify replies to a cold outbound email. Output two independent labels.

reply_class (INTENT — what happens next):
- positive: wants a call, proposes times, asks to book, or asks a clear buying question
- referral: points to a colleague as the right person
- info_request: asks for detail/pricing/a deck before agreeing to anything
- neutral: acknowledgement, "not right now", "come back later"
- negative: explicit no, already using a competitor, not a fit, no budget
- opt_out: asks to be removed, stop, unsubscribe, "do not contact"
- auto_reply: out-of-office or autoresponder
- bounce: delivery failure notice

reply_sentiment (TONE only): warm | neutral | cold | annoyed

Rules:
- Judge intent by what the sender will DO, not how nice they were. A friendly
  rejection is negative intent with warm sentiment.
- Any request to stop is opt_out regardless of tone, and outranks every other
  class. When in doubt between opt_out and negative, choose opt_out.
- "Send me times" or "how does Tuesday look" is positive, however terse.
- Do not infer enthusiasm from exclamation marks.

Output STRICT JSON:
{"reply_class": "...", "reply_sentiment": "...", "confidence": 0.0-1.0,
 "rationale": "one sentence", "suggested_action": "one short imperative"}"""

# Deterministic pre-checks. Cheaper than a model call and safer for the two
# classes where a mistake is expensive.
OPT_OUT_RE = re.compile(
    r"\b(unsubscribe|remove me|opt.?out|do not (contact|email)|stop emailing|"
    r"take me off|not interested.{0,20}stop)\b", re.I)
AUTO_RE = re.compile(
    r"\b(out of (the )?office|on annual leave|automatic reply|autoreply|"
    r"maternity leave|i am currently away|will be back on)\b", re.I)
BOUNCE_RE = re.compile(
    r"\b(delivery status notification|undeliverable|address not found|"
    r"mailbox (is )?full|550 5\.\d\.\d|recipient rejected)\b", re.I)


@dataclass
class Classification:
    reply_class: str
    reply_sentiment: str
    confidence: float
    rationale: str
    suggested_action: str
    method: str = "llm"

    @property
    def counts_as_positive(self) -> bool:
        return self.reply_class in COUNTS_AS_POSITIVE

    @property
    def counts_as_reply(self) -> bool:
        return self.reply_class not in NOT_A_REPLY


def pre_classify(body: str) -> Classification | None:
    """Deterministic first pass. Opt-outs and bounces must never depend on a
    model's judgement — the cost of missing one is a complaint or a blocklist."""
    if BOUNCE_RE.search(body):
        return Classification("bounce", "neutral", 1.0, "delivery failure notice",
                              "mark lead bounced; do not retry", "rule")
    if OPT_OUT_RE.search(body):
        return Classification("opt_out", "cold", 1.0, "explicit removal request",
                              "suppress permanently across all campaigns", "rule")
    if AUTO_RE.search(body):
        return Classification("auto_reply", "neutral", 1.0, "autoresponder",
                              "do not count as a reply; re-queue after return date", "rule")
    return None


def classify_reply(body: str, client=None, model: str = "claude-haiku-4-5-20251001") -> Classification:
    hit = pre_classify(body)
    if hit:
        return hit
    if client is None:
        import anthropic
        from s1_validate.config import settings
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    msg = client.messages.create(
        model=model, max_tokens=400, system=SYSTEM,
        messages=[{"role": "user", "content": f"Reply body:\n\n{body[:4000]}"}])
    t = msg.content[0].text
    d = json.loads(t[t.find("{"):t.rfind("}") + 1])
    return Classification(
        reply_class=d.get("reply_class", "neutral"),
        reply_sentiment=d.get("reply_sentiment", "neutral"),
        confidence=float(d.get("confidence", 0.0)),
        rationale=d.get("rationale", ""),
        suggested_action=d.get("suggested_action", ""),
    )
