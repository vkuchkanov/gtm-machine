"""S5 approval gate — the hard stop between a prepared batch and a sent email.

FOUNDER DIRECTIVE (2026-07-27): "no emails will be sent, even within the same
campaign, without first confirming with the user."

This supersedes the architecture's original "approval-gated per campaign"
autonomy level. Approval is now per BATCH, and approving campaign G4-H1-C1
grants no authority to send touch 2 of that same campaign three days later.

Consequences, stated plainly so nobody re-introduces them by accident:
  - There is NO scheduled auto-send anywhere in this system.
  - The scheduler does not send. It PREPARES a batch, records it as
    pending_approval, and notifies the founder. Nothing leaves without a
    fresh, explicit, batch-scoped approval.
  - An approval token is bound to one batch id, one touch, one lead set,
    and one rendered copy hash. Change any of them and the approval dies.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta

APPROVAL_TTL_HOURS = 24   # stale approvals expire; re-confirm rather than assume


@dataclass
class Batch:
    batch_id: str
    campaign_id: str
    sequence_id: str
    step_no: int
    lead_ids: list[str]
    rendered: list[dict]            # [{lead_id, subject, body}] — exactly what sends
    prepared_at: str
    state: str = "pending_approval"  # pending_approval | approved | sent | expired | cancelled
    approved_by: str | None = None
    approved_at: str | None = None
    content_hash: str = ""
    blocked: list[dict] = field(default_factory=list)   # leads held back + reason

    def compute_hash(self) -> str:
        """Binds the approval to the exact copy and the exact recipient set."""
        payload = json.dumps(
            {"batch": self.batch_id, "step": self.step_no,
             "leads": sorted(self.lead_ids),
             "content": sorted((r["lead_id"], r["subject"], r["body"])
                               for r in self.rendered)},
            sort_keys=True).encode()
        return hashlib.sha256(payload).hexdigest()[:16]

    def to_dict(self) -> dict:
        return asdict(self)


class ApprovalError(RuntimeError):
    pass


def prepare_batch(batch: Batch) -> Batch:
    batch.content_hash = batch.compute_hash()
    batch.state = "pending_approval"
    return batch


def approve(batch: Batch, approver: str, confirmed_hash: str) -> Batch:
    """Approval must quote the hash the founder actually reviewed."""
    if batch.state != "pending_approval":
        raise ApprovalError(f"batch {batch.batch_id} is {batch.state}, not awaiting approval")
    if confirmed_hash != batch.content_hash:
        raise ApprovalError(
            "content changed since review — approval refused. "
            f"reviewed {confirmed_hash}, current {batch.content_hash}")
    batch.state = "approved"
    batch.approved_by = approver
    batch.approved_at = datetime.now(timezone.utc).isoformat()
    return batch


def assert_sendable(batch: Batch) -> None:
    """Called immediately before the send loop. Raises rather than returns —
    a falsy return value is too easy to ignore in a hurry."""
    if batch.state != "approved":
        raise ApprovalError(
            f"REFUSED: batch {batch.batch_id} state={batch.state}. "
            "Every batch needs its own explicit approval — approving an earlier "
            "touch of this campaign does not authorise this one.")
    if batch.compute_hash() != batch.content_hash:
        raise ApprovalError("REFUSED: content mutated after approval")
    approved = datetime.fromisoformat(batch.approved_at)
    age = datetime.now(timezone.utc) - approved
    if age > timedelta(hours=APPROVAL_TTL_HOURS):
        raise ApprovalError(
            f"REFUSED: approval is {age.total_seconds() / 3600:.1f}h old "
            f"(limit {APPROVAL_TTL_HOURS}h) — reply state may have changed; re-confirm")


def scheduler_tick(due_batches: list[Batch]) -> dict:
    """What the scheduler is allowed to do: prepare and notify. Never send."""
    prepared = [prepare_batch(b) for b in due_batches]
    return {
        "prepared": [b.batch_id for b in prepared],
        "action_required": "founder approval",
        "sent": [],   # structurally always empty — the scheduler has no send path
        "notify": [{"batch_id": b.batch_id, "campaign": b.campaign_id,
                    "step": b.step_no, "leads": len(b.lead_ids),
                    "hash": b.content_hash} for b in prepared],
    }
