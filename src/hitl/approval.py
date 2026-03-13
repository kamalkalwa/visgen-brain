"""Human-in-the-loop approval gates for risky agent actions.

Research basis:
- LangGraph: Built-in HITL via interrupt mechanism
- OpenAI Agents SDK: Guardrails + tripwire for approval gates
- AutoGen: Human oversight as core feature

Every production agent framework has HITL. This module classifies
actions by risk level and pauses execution for human approval
on risky operations.
"""
import uuid
import asyncio
import logging
from enum import Enum
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


class ActionRisk(Enum):
    """Risk levels for agent actions."""
    SAFE = "safe"           # Read-only, reversible — auto-approve
    MODERATE = "moderate"   # Write within scope — log and proceed
    RISKY = "risky"         # External side effects — requires approval
    FORBIDDEN = "forbidden" # Never allow


# Default risk classification for tools and actions
DEFAULT_RISK_MAP = {
    # File operations
    "file.read": ActionRisk.SAFE,
    "file.list": ActionRisk.SAFE,
    "file.write": ActionRisk.MODERATE,
    "file.copy": ActionRisk.MODERATE,
    "file.move": ActionRisk.RISKY,
    "file.delete": ActionRisk.RISKY,

    # Browser operations
    "browser.navigate": ActionRisk.SAFE,
    "browser.screenshot": ActionRisk.SAFE,
    "browser.click": ActionRisk.MODERATE,
    "browser.fill": ActionRisk.MODERATE,
    "browser.submit": ActionRisk.RISKY,

    # Code execution
    "code.execute": ActionRisk.RISKY,
    "code.install_package": ActionRisk.RISKY,

    # Communication
    "email.send": ActionRisk.RISKY,
    "email.read": ActionRisk.SAFE,

    # Database
    "database.query": ActionRisk.SAFE,
    "database.insert": ActionRisk.MODERATE,
    "database.update": ActionRisk.MODERATE,
    "database.delete": ActionRisk.RISKY,
    "database.drop": ActionRisk.FORBIDDEN,
    "database.truncate": ActionRisk.FORBIDDEN,

    # Desktop
    "desktop.screenshot": ActionRisk.SAFE,
    "desktop.click": ActionRisk.RISKY,
    "desktop.type": ActionRisk.RISKY,

    # Social media
    "social_media.post": ActionRisk.RISKY,
    "social_media.read": ActionRisk.SAFE,
}


@dataclass
class ApprovalRequest:
    """A request for human approval of a risky action."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    action: str = ""
    tool: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    risk: ActionRisk = ActionRisk.RISKY
    reason: str = ""
    graph_id: Optional[str] = None
    node_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    timeout_seconds: float = 300.0  # 5 minutes default

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "action": self.action,
            "tool": self.tool,
            "params": self.params,
            "risk": self.risk.value,
            "reason": self.reason,
            "graph_id": self.graph_id,
            "node_id": self.node_id,
            "created_at": self.created_at,
            "timeout_seconds": self.timeout_seconds,
        }


@dataclass
class ApprovalDecision:
    """Human decision on an approval request."""
    request_id: str
    approved: bool
    reason: Optional[str] = None
    decided_by: Optional[str] = None
    decided_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


class ForbiddenActionError(Exception):
    """Raised when a forbidden action is attempted."""
    def __init__(self, action: str, tool: str):
        super().__init__(f"Forbidden action: {tool}.{action}")
        self.action = action
        self.tool = tool


class ApprovalTimeoutError(Exception):
    """Raised when approval request times out."""
    def __init__(self, request_id: str, timeout: float):
        super().__init__(f"Approval request {request_id} timed out after {timeout}s")
        self.request_id = request_id
        self.timeout = timeout


class ApprovalRejectedError(Exception):
    """Raised when human rejects an action."""
    def __init__(self, request_id: str, reason: Optional[str] = None):
        msg = f"Action rejected by human (request {request_id})"
        if reason:
            msg += f": {reason}"
        super().__init__(msg)
        self.request_id = request_id
        self.reason = reason


class ApprovalGate:
    """Gate that pauses execution for human approval on risky actions.

    Usage:
        gate = ApprovalGate()

        # Register a notification callback (e.g., WebSocket, Slack)
        gate.on_approval_needed(my_notification_handler)

        # Check an action — auto-approves safe actions, blocks forbidden,
        # pauses for risky actions
        await gate.check("file", "delete", {"path": "/data/important.csv"})

        # In a separate process/endpoint, approve or reject:
        gate.decide(request_id, approved=True, reason="Looks good")
    """

    def __init__(self, risk_map: Optional[Dict[str, ActionRisk]] = None,
                 default_risk: ActionRisk = ActionRisk.MODERATE,
                 auto_approve_safe: bool = True,
                 auto_approve_moderate: bool = True):
        self.risk_map = risk_map or dict(DEFAULT_RISK_MAP)
        self.default_risk = default_risk
        self.auto_approve_safe = auto_approve_safe
        self.auto_approve_moderate = auto_approve_moderate

        self._pending: Dict[str, ApprovalRequest] = {}
        self._decisions: Dict[str, asyncio.Event] = {}
        self._decision_results: Dict[str, ApprovalDecision] = {}
        self._notification_callbacks: List[Callable] = []
        self._history: List[Dict] = []

    def classify_risk(self, tool: str, action: str) -> ActionRisk:
        """Classify the risk level of a tool action."""
        key = f"{tool}.{action}"
        return self.risk_map.get(key, self.default_risk)

    def on_approval_needed(self, callback: Callable):
        """Register a callback for when approval is needed.

        Callback signature: async def handler(request: ApprovalRequest)
        """
        self._notification_callbacks.append(callback)

    async def check(self, tool: str, action: str, params: Dict[str, Any],
                    graph_id: Optional[str] = None,
                    node_id: Optional[str] = None,
                    timeout: float = 300.0) -> bool:
        """Check if an action is allowed. Blocks for risky actions.

        Returns True if approved, raises on rejection/timeout/forbidden.
        """
        risk = self.classify_risk(tool, action)

        # Record in history
        self._history.append({
            "tool": tool, "action": action, "risk": risk.value,
            "timestamp": datetime.utcnow().isoformat()
        })

        if risk == ActionRisk.FORBIDDEN:
            raise ForbiddenActionError(action, tool)

        if risk == ActionRisk.SAFE and self.auto_approve_safe:
            logger.debug(f"Auto-approved safe action: {tool}.{action}")
            return True

        if risk == ActionRisk.MODERATE and self.auto_approve_moderate:
            logger.info(f"Auto-approved moderate action: {tool}.{action}")
            return True

        # RISKY — require human approval
        request = ApprovalRequest(
            action=action,
            tool=tool,
            params=params,
            risk=risk,
            reason=f"Action '{tool}.{action}' classified as {risk.value}",
            graph_id=graph_id,
            node_id=node_id,
            timeout_seconds=timeout,
        )

        return await self._request_approval(request)

    async def _request_approval(self, request: ApprovalRequest) -> bool:
        """Send approval request and wait for human decision."""
        self._pending[request.id] = request
        self._decisions[request.id] = asyncio.Event()

        logger.warning(
            f"APPROVAL REQUIRED: {request.tool}.{request.action} "
            f"(request {request.id}, timeout {request.timeout_seconds}s)"
        )

        # Notify via callbacks
        for callback in self._notification_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(request)
                else:
                    callback(request)
            except Exception as e:
                logger.error(f"Notification callback failed: {e}")

        # Wait for decision
        try:
            await asyncio.wait_for(
                self._decisions[request.id].wait(),
                timeout=request.timeout_seconds
            )
        except asyncio.TimeoutError:
            self._cleanup_request(request.id)
            raise ApprovalTimeoutError(request.id, request.timeout_seconds)

        # Process decision
        decision = self._decision_results.get(request.id)
        self._cleanup_request(request.id)

        if decision and decision.approved:
            logger.info(f"Action approved: {request.tool}.{request.action}")
            return True
        else:
            reason = decision.reason if decision else None
            raise ApprovalRejectedError(request.id, reason)

    def decide(self, request_id: str, approved: bool,
               reason: Optional[str] = None, decided_by: Optional[str] = None):
        """Submit a human decision for a pending approval request."""
        if request_id not in self._pending:
            raise ValueError(f"No pending request with ID {request_id}")

        decision = ApprovalDecision(
            request_id=request_id,
            approved=approved,
            reason=reason,
            decided_by=decided_by,
        )
        self._decision_results[request_id] = decision
        self._decisions[request_id].set()

        status = "APPROVED" if approved else "REJECTED"
        logger.info(f"Decision {status} for request {request_id}")

    def _cleanup_request(self, request_id: str):
        """Clean up after a request is resolved."""
        self._pending.pop(request_id, None)
        self._decisions.pop(request_id, None)

    @property
    def pending_requests(self) -> List[ApprovalRequest]:
        """Get all pending approval requests."""
        return list(self._pending.values())

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    def get_history(self, limit: int = 50) -> List[Dict]:
        """Get recent action history."""
        return self._history[-limit:]
