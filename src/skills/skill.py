from __future__ import annotations

import uuid
from typing import List, Optional

from pydantic import BaseModel


class Skill(BaseModel):
    """A reusable, executable skill extracted from successful task executions.

    Skills carry Bayesian success tracking so the agent can prefer
    high-confidence, high-success-rate skills when planning.
    """

    id: str = ""
    name: str
    description: str
    code: str  # Executable Python code
    prerequisites: List[str] = []  # Skill IDs this depends on
    tags: List[str] = []  # For categorization
    success_count: int = 0
    failure_count: int = 0
    version: int = 1
    created_by: str = ""  # Episode ID that generated this

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.id:
            self.id = str(uuid.uuid4())

    @property
    def success_rate(self) -> float:
        """Bayesian success rate with Laplace smoothing prior."""
        total = self.success_count + self.failure_count
        if total == 0:
            return 0.5  # Uninformative prior
        # Laplace smoothing: (successes + 1) / (total + 2)
        return (self.success_count + 1) / (total + 2)

    @property
    def confidence(self) -> float:
        """Confidence in the success rate estimate (0-1).

        Confidence grows monotonically with the number of observations,
        approaching 1 asymptotically.
        """
        total = self.success_count + self.failure_count
        return 1 - (1 / (1 + total))

    def record_outcome(self, success: bool) -> None:
        """Record a skill execution outcome."""
        if success:
            self.success_count += 1
        else:
            self.failure_count += 1
