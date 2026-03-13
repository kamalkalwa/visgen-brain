from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.skills.library import SkillLibrary
from src.skills.extractor import SkillExtractor
from src.skills.skill import Skill


class SkillAwarePlanner:
    """Integrates the skill library into the planning process.

    Before generating a new plan, checks if existing skills can solve
    subtasks.  This avoids re-deriving solutions from scratch.
    """

    def __init__(self, library: SkillLibrary, llm: Any = None) -> None:
        self.library = library
        self.llm = llm
        self._extractor = SkillExtractor(llm=llm, library=library)

    # ------------------------------------------------------------------
    # Plan enhancement
    # ------------------------------------------------------------------

    async def enhance_plan(
        self,
        task: str,
        subtasks: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Enhance subtasks with matching skills from the library.

        For each subtask:
        1. Search library for matching skills
        2. If found with high confidence, attach skill to subtask
        3. Mark subtask as ``"skill_assisted": True``

        Returns the enhanced subtask list (mutated in place for convenience).
        """
        for subtask in subtasks:
            description = subtask.get("description", subtask.get("name", ""))
            if not description:
                continue

            candidates = await self.library.find_skills(
                description, top_k=3, min_confidence=0.3
            )

            if not candidates:
                continue

            best = candidates[0]
            # Only attach if the skill has a reasonable success rate
            if best.success_rate >= 0.5 and best.confidence >= 0.3:
                subtask["skill_id"] = best.id
                subtask["skill_name"] = best.name
                subtask["skill_code"] = best.code
                subtask["skill_success_rate"] = round(best.success_rate, 4)
                subtask["skill_assisted"] = True

        return subtasks

    # ------------------------------------------------------------------
    # Context for planner LLM
    # ------------------------------------------------------------------

    async def get_skill_context(self, task: str) -> str:
        """Return relevant skills as context for the planner LLM.

        Produces a human-readable block that can be prepended or appended
        to a planning prompt so the LLM knows which skills are available.
        """
        skills = await self.library.find_skills(task, top_k=5, min_confidence=0.2)

        if not skills:
            return "No relevant skills found in the skill library."

        lines = ["## Available Skills from Library", ""]
        for i, skill in enumerate(skills, 1):
            lines.append(
                f"{i}. **{skill.name}** (success={skill.success_rate:.0%}, "
                f"confidence={skill.confidence:.0%})"
            )
            lines.append(f"   {skill.description}")
            if skill.tags:
                lines.append(f"   Tags: {', '.join(skill.tags)}")
            lines.append("")

        lines.append(
            "If any of these skills match a subtask, you can reuse them "
            "instead of planning from scratch."
        )
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Post-execution learning loop
    # ------------------------------------------------------------------

    async def post_execution_learn(
        self,
        task: str,
        episode: Any,
        success: bool,
    ) -> Optional[Skill]:
        """After execution, learn from the experience.

        - If successful: attempt skill extraction and store in library.
        - Always: update outcome tracking for any skills that were used
          during the episode.

        Returns the newly extracted ``Skill`` if one was created, else ``None``.
        """
        # Update outcomes for skills that were used in this episode
        used_skill_ids = _extract_used_skill_ids(episode)
        for skill_id in used_skill_ids:
            await self.library.update_outcome(skill_id, success)

        # Only attempt extraction from successful episodes
        if not success:
            return None

        return await self._extractor.extract_from_episode(episode)


# ======================================================================
# Private helpers
# ======================================================================


def _extract_used_skill_ids(episode: Any) -> List[str]:
    """Best-effort extraction of skill IDs used in an episode."""
    ids: List[str] = []

    # Check top-level attribute
    if isinstance(episode, dict):
        raw = episode.get("used_skill_ids", episode.get("skill_ids", []))
    else:
        raw = getattr(episode, "used_skill_ids", getattr(episode, "skill_ids", []))

    if isinstance(raw, list):
        ids.extend(str(sid) for sid in raw)

    # Also scan steps for skill_id references
    steps = episode.get("steps", []) if isinstance(episode, dict) else getattr(episode, "steps", [])
    for step in steps:
        sid = step.get("skill_id") if isinstance(step, dict) else getattr(step, "skill_id", None)
        if sid is not None and str(sid) not in ids:
            ids.append(str(sid))

    return ids
