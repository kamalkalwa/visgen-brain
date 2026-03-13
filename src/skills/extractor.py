from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from src.skills.skill import Skill
from src.skills.library import SkillLibrary


# Default extraction prompt template ----------------------------------

_EXTRACTION_PROMPT = """\
You are a Skill Extractor for an autonomous AI agent.

Given a completed task episode, determine whether the execution contains a
reusable pattern that should be saved as a *skill* in the agent's skill library.

## Episode Summary
Task: {task}
Outcome: {outcome}
Steps:
{steps}

## Instructions
1. Decide whether this execution is **reusable** — i.e., can it be
   generalised to solve a class of similar tasks in the future?
   If the episode is too specific or trivial, reply with:
   ```json
   {{"reusable": false}}
   ```
2. If it IS reusable, extract the following and reply with JSON only:
   ```json
   {{
     "reusable": true,
     "name": "<concise_snake_case_name>",
     "description": "<1-2 sentence description of what this skill does>",
     "code": "<executable Python code that implements the skill>",
     "tags": ["<tag1>", "<tag2>"],
     "prerequisites": []
   }}
   ```

Important guidelines:
- The *code* field must be self-contained, executable Python.
- Use descriptive variable names and include a module-level docstring.
- Tags should cover the domain, action type, and tools used.
- Only populate *prerequisites* with skill IDs if the skill truly depends
  on another skill already in the library.
- Return ONLY valid JSON — no markdown fences, no extra commentary.
"""

_COMPRESSION_PROMPT = """\
You are a Procedure Compressor for an autonomous AI agent (inspired by MACLA).

Given multiple related skills, compress them into a **single higher-level
skill** that achieves the same combined effect more efficiently.

## Skills to compress
{skills_json}

## Instructions
Return a single JSON object:
```json
{{
  "name": "<concise_snake_case_name>",
  "description": "<what the compressed skill does>",
  "code": "<combined executable Python code>",
  "tags": ["<tag1>", "<tag2>"],
  "prerequisites": []
}}
```

Guidelines:
- Remove redundant setup/teardown between the individual skills.
- The compressed code must be self-contained.
- Tags should be the union of the input skills' tags plus "compressed".
- Return ONLY valid JSON.
"""


class SkillExtractor:
    """Auto-extract reusable skills from successful task executions.

    After a successful episode, analyses the execution to determine if
    it contains a reusable pattern that should be saved as a skill.
    Inspired by VOYAGER's automatic curriculum and MACLA's procedure compression.
    """

    def __init__(self, llm: Any = None, library: Optional[SkillLibrary] = None) -> None:
        self.llm = llm
        self.library = library or SkillLibrary()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def extract_from_episode(self, episode: Any) -> Optional[Skill]:
        """Analyse a completed episode and extract a skill if reusable.

        Uses LLM to:
        1. Determine if the execution pattern is reusable
        2. Extract name, description, code, and tags
        3. Check for duplicates in existing library

        *episode* is expected to be a dict-like or object with at least:
            - task (str)
            - outcome (str)  — e.g. "success" / "failure"
            - steps (list)   — list of dicts or objects describing each step

        Returns a ``Skill`` if one was extracted and added to the library,
        or ``None`` if the episode is not reusable.
        """
        prompt = await self._build_extraction_prompt(episode)
        raw_response = await self._call_llm(prompt)
        if raw_response is None:
            return None

        parsed = _safe_json_parse(raw_response)
        if parsed is None or not parsed.get("reusable", False):
            return None

        skill = Skill(
            id=str(uuid.uuid4()),
            name=parsed.get("name", "unnamed_skill"),
            description=parsed.get("description", ""),
            code=parsed.get("code", ""),
            tags=parsed.get("tags", []),
            prerequisites=parsed.get("prerequisites", []),
            created_by=_get_episode_id(episode),
        )

        # Check for duplicates
        existing_id = await self._is_duplicate(skill)
        if existing_id is not None:
            # Bump version of existing skill rather than creating a new one
            existing = await self.library.get_skill(existing_id)
            if existing is not None:
                await self.library.update_skill(
                    existing_id,
                    code=skill.code,
                    version=existing.version + 1,
                )
            return None

        await self.library.add_skill(skill)
        return skill

    async def compress_skills(self, skill_ids: List[str]) -> Optional[Skill]:
        """Compress multiple related skills into a single higher-level skill.

        Inspired by MACLA's procedure compression.
        """
        skills: List[Skill] = []
        for sid in skill_ids:
            skill = await self.library.get_skill(sid)
            if skill is not None:
                skills.append(skill)

        if len(skills) < 2:
            return None

        skills_json = json.dumps(
            [s.model_dump(include={"name", "description", "code", "tags"}) for s in skills],
            indent=2,
        )
        prompt = _COMPRESSION_PROMPT.format(skills_json=skills_json)
        raw_response = await self._call_llm(prompt)
        if raw_response is None:
            return None

        parsed = _safe_json_parse(raw_response)
        if parsed is None:
            return None

        compressed = Skill(
            id=str(uuid.uuid4()),
            name=parsed.get("name", "compressed_skill"),
            description=parsed.get("description", ""),
            code=parsed.get("code", ""),
            tags=parsed.get("tags", []),
            prerequisites=parsed.get("prerequisites", []),
        )

        await self.library.add_skill(compressed)
        return compressed

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _is_duplicate(self, skill: Skill) -> Optional[str]:
        """Check if a similar skill already exists.

        Uses keyword matching on name and description against the library.
        Returns existing skill ID if duplicate, None otherwise.
        """
        candidates = await self.library.find_skills(
            f"{skill.name} {skill.description}", top_k=3
        )
        for candidate in candidates:
            # Simple heuristic: if name tokens overlap significantly, treat as duplicate
            new_tokens = set(skill.name.lower().replace("_", " ").split())
            existing_tokens = set(candidate.name.lower().replace("_", " ").split())
            if not new_tokens or not existing_tokens:
                continue
            overlap = len(new_tokens & existing_tokens) / max(len(new_tokens), len(existing_tokens))
            if overlap >= 0.7:
                return candidate.id
        return None

    async def _build_extraction_prompt(self, episode: Any) -> str:
        """Build the LLM prompt for skill extraction."""
        task = _get_attr(episode, "task", "unknown task")
        outcome = _get_attr(episode, "outcome", "unknown")
        raw_steps = _get_attr(episode, "steps", [])

        step_lines: List[str] = []
        for i, step in enumerate(raw_steps, 1):
            if isinstance(step, dict):
                action = step.get("action", step.get("description", str(step)))
                result = step.get("result", step.get("output", ""))
                step_lines.append(f"  {i}. Action: {action}  |  Result: {result}")
            else:
                step_lines.append(f"  {i}. {step}")

        return _EXTRACTION_PROMPT.format(
            task=task,
            outcome=outcome,
            steps="\n".join(step_lines) if step_lines else "  (no steps recorded)",
        )

    async def _call_llm(self, prompt: str) -> Optional[str]:
        """Call the LLM with *prompt*. Returns raw text or None."""
        if self.llm is None:
            return None

        # Support both coroutine and sync LLM interfaces
        if hasattr(self.llm, "generate"):
            response = self.llm.generate(prompt)
            # If the LLM returns a coroutine, await it
            if hasattr(response, "__await__"):
                response = await response
            # If response is a dataclass / object with a `text` attribute
            if hasattr(response, "text"):
                return response.text
            return str(response)

        if callable(self.llm):
            response = self.llm(prompt)
            if hasattr(response, "__await__"):
                response = await response
            if hasattr(response, "text"):
                return response.text
            return str(response)

        return None


# ======================================================================
# Module-level helpers
# ======================================================================


def _get_attr(obj: Any, key: str, default: Any = None) -> Any:
    """Get attribute from either a dict or an object."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _get_episode_id(episode: Any) -> str:
    """Best-effort extraction of an episode identifier."""
    for attr in ("id", "episode_id", "uid"):
        val = _get_attr(episode, attr)
        if val is not None:
            return str(val)
    return ""


def _safe_json_parse(text: str) -> Optional[Dict]:
    """Try to parse JSON from LLM output, tolerating markdown fences."""
    text = text.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```json) and last line (```)
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
