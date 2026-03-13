from __future__ import annotations

import re
from collections import defaultdict
from typing import Dict, List, Optional, Set

from src.skills.skill import Skill


class SkillLibrary:
    """Store, retrieve, and manage reusable skills.

    Supports:
    - CRUD operations on skills
    - Keyword-based search by description/name/tags
    - Bayesian success tracking
    - Skill composition (chaining prerequisites)
    - Import/export for sharing
    """

    def __init__(self) -> None:
        self._skills: Dict[str, Skill] = {}
        self._name_index: Dict[str, str] = {}  # name -> id
        self._tag_index: Dict[str, Set[str]] = defaultdict(set)  # tag -> set of ids

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    async def add_skill(self, skill: Skill) -> str:
        """Add a skill to the library. Returns skill ID."""
        self._skills[skill.id] = skill
        self._name_index[skill.name.lower()] = skill.id
        for tag in skill.tags:
            self._tag_index[tag.lower()].add(skill.id)
        return skill.id

    async def get_skill(self, skill_id: str) -> Optional[Skill]:
        """Get a skill by ID."""
        return self._skills.get(skill_id)

    async def remove_skill(self, skill_id: str) -> bool:
        """Remove a skill from the library."""
        skill = self._skills.pop(skill_id, None)
        if skill is None:
            return False
        self._name_index.pop(skill.name.lower(), None)
        for tag in skill.tags:
            tag_key = tag.lower()
            if tag_key in self._tag_index:
                self._tag_index[tag_key].discard(skill_id)
                if not self._tag_index[tag_key]:
                    del self._tag_index[tag_key]
        return True

    async def update_skill(self, skill_id: str, **updates) -> Skill:
        """Update skill fields. Raises KeyError if skill not found."""
        skill = self._skills.get(skill_id)
        if skill is None:
            raise KeyError(f"Skill {skill_id} not found")

        # Remove old index entries before mutation
        old_name = skill.name.lower()
        old_tags = {t.lower() for t in skill.tags}

        for field, value in updates.items():
            if hasattr(skill, field):
                setattr(skill, field, value)

        # Rebuild indices
        if old_name != skill.name.lower():
            self._name_index.pop(old_name, None)
            self._name_index[skill.name.lower()] = skill.id

        new_tags = {t.lower() for t in skill.tags}
        for removed_tag in old_tags - new_tags:
            if removed_tag in self._tag_index:
                self._tag_index[removed_tag].discard(skill_id)
                if not self._tag_index[removed_tag]:
                    del self._tag_index[removed_tag]
        for added_tag in new_tags - old_tags:
            self._tag_index[added_tag].add(skill_id)

        return skill

    # ------------------------------------------------------------------
    # Search / retrieval
    # ------------------------------------------------------------------

    async def find_skills(
        self,
        query: str,
        top_k: int = 5,
        min_confidence: float = 0.0,
    ) -> List[Skill]:
        """Find skills matching *query* by keyword search on name, description, tags.

        Ranking = relevance_score * success_rate.
        Results filtered by *min_confidence*.
        """
        if not query.strip():
            return []

        tokens = _tokenize(query)
        scored: List[tuple[float, Skill]] = []

        for skill in self._skills.values():
            if skill.confidence < min_confidence:
                continue

            relevance = _relevance_score(tokens, skill)
            if relevance <= 0:
                continue

            score = relevance * skill.success_rate
            scored.append((score, skill))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [skill for _, skill in scored[:top_k]]

    async def find_by_tags(self, tags: List[str]) -> List[Skill]:
        """Find skills matching any of the given tags."""
        ids: Set[str] = set()
        for tag in tags:
            ids.update(self._tag_index.get(tag.lower(), set()))
        return [self._skills[sid] for sid in ids if sid in self._skills]

    # ------------------------------------------------------------------
    # Outcome tracking
    # ------------------------------------------------------------------

    async def update_outcome(self, skill_id: str, success: bool) -> None:
        """Record success/failure for Bayesian tracking."""
        skill = self._skills.get(skill_id)
        if skill is not None:
            skill.record_outcome(success)

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------

    async def compose(self, skill_ids: List[str]) -> str:
        """Compose multiple skills into a single executable.

        Resolves prerequisites via topological sort and concatenates the
        code blocks in dependency order.  Returns combined code string.
        """
        # Gather the full dependency set
        all_ids = list(skill_ids)
        visited: Set[str] = set()
        queue = list(skill_ids)
        while queue:
            sid = queue.pop(0)
            if sid in visited:
                continue
            visited.add(sid)
            skill = self._skills.get(sid)
            if skill is None:
                continue
            for prereq in skill.prerequisites:
                if prereq not in visited:
                    all_ids.append(prereq)
                    queue.append(prereq)

        # Topological sort (Kahn's algorithm)
        ordered = _topological_sort(
            {sid: self._skills[sid] for sid in visited if sid in self._skills}
        )

        parts: List[str] = []
        for skill in ordered:
            parts.append(f"# --- Skill: {skill.name} (v{skill.version}) ---")
            parts.append(skill.code)
            parts.append("")

        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Import / export
    # ------------------------------------------------------------------

    async def export_library(self) -> dict:
        """Export all skills as a JSON-serializable dict."""
        return {
            "version": 1,
            "skills": [skill.model_dump() for skill in self._skills.values()],
        }

    async def import_library(self, data: dict) -> None:
        """Import skills from exported data (additive)."""
        for skill_data in data.get("skills", []):
            skill = Skill(**skill_data)
            await self.add_skill(skill)

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    def get_stats(self) -> dict:
        """Get library statistics: total skills, avg success rate, top skills."""
        skills = list(self._skills.values())
        total = len(skills)
        if total == 0:
            return {
                "total_skills": 0,
                "avg_success_rate": 0.0,
                "top_skills": [],
                "total_tags": 0,
            }

        avg_sr = sum(s.success_rate for s in skills) / total
        top = sorted(skills, key=lambda s: s.success_rate * s.confidence, reverse=True)[:5]

        return {
            "total_skills": total,
            "avg_success_rate": round(avg_sr, 4),
            "top_skills": [
                {"id": s.id, "name": s.name, "success_rate": round(s.success_rate, 4), "confidence": round(s.confidence, 4)}
                for s in top
            ],
            "total_tags": len(self._tag_index),
        }


# ======================================================================
# Private helpers
# ======================================================================

_SPLIT_RE = re.compile(r"[\s\-_/]+")


def _tokenize(text: str) -> List[str]:
    """Lowercase, split, and deduplicate tokens."""
    return list({t for t in _SPLIT_RE.split(text.lower()) if t})


def _relevance_score(tokens: List[str], skill: Skill) -> float:
    """Compute a simple keyword-overlap relevance score."""
    searchable = " ".join(
        [skill.name.lower(), skill.description.lower()] + [t.lower() for t in skill.tags]
    )
    hits = sum(1 for t in tokens if t in searchable)
    return hits / len(tokens) if tokens else 0.0


def _topological_sort(skills: Dict[str, Skill]) -> List[Skill]:
    """Return skills in dependency order (prerequisites first)."""
    in_degree: Dict[str, int] = {sid: 0 for sid in skills}
    adjacency: Dict[str, List[str]] = {sid: [] for sid in skills}

    for sid, skill in skills.items():
        for prereq in skill.prerequisites:
            if prereq in skills:
                adjacency[prereq].append(sid)
                in_degree[sid] += 1

    queue = [sid for sid, deg in in_degree.items() if deg == 0]
    ordered: List[Skill] = []

    while queue:
        sid = queue.pop(0)
        ordered.append(skills[sid])
        for neighbor in adjacency[sid]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    # If there are cycles, append remaining skills at the end
    visited_ids = {s.id for s in ordered}
    for sid, skill in skills.items():
        if sid not in visited_ids:
            ordered.append(skill)

    return ordered
