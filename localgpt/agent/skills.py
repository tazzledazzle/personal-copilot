"""
Skills: load SKILL.md from a directory and build system-prompt block.

OpenClaw-compatible: frontmatter with name, description, disable-model-invocation.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Skill:
    """A single skill from SKILL.md."""

    name: str
    description: str
    body: str
    include_in_prompt: bool = True

    def full_content(self) -> str:
        """Name + description + body for injection."""
        parts = [f"# {self.name}", f"{self.description}", "", self.body.strip()]
        return "\n".join(parts).strip()


def _parse_frontmatter(content: str) -> tuple[dict[str, str], str]:
    """Split content into frontmatter dict and body. Frontmatter is YAML-like key: value."""
    content = content.strip()
    if not content.startswith("---"):
        return {}, content
    lines = content.splitlines()
    if lines[0].strip() != "---":
        return {}, content
    end = 1
    while end < len(lines) and lines[end].strip() != "---":
        end += 1
    if end >= len(lines):
        return {}, content
    fm_lines = lines[1:end]
    body = "\n".join(lines[end + 1 :]).strip()
    frontmatter: dict[str, str] = {}
    for line in fm_lines:
        if ":" in line:
            k, v = line.split(":", 1)
            frontmatter[k.strip().lower().replace("-", "_")] = v.strip().strip('"').strip("'")
    return frontmatter, body


def _extract_description(body: str, max_len: int = 200) -> str:
    """First non-empty paragraph or first line."""
    for line in body.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line[:max_len] + ("..." if len(line) > max_len else "")
    return "No description"


def load_skill(path: Path, dir_name: str) -> Skill | None:
    """Load one skill from a SKILL.md file."""
    if not path.exists():
        return None
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    frontmatter, body = _parse_frontmatter(content)
    name = frontmatter.get("name") or dir_name
    description = frontmatter.get("description") or _extract_description(body)
    disable = frontmatter.get("disable_model_invocation", "").lower() in ("true", "1", "yes")
    return Skill(
        name=name,
        description=description,
        body=body,
        include_in_prompt=not disable,
    )


def load_skills_from_dir(skills_dir: Path) -> list[Skill]:
    """
    Load all skills from a directory. Each subdirectory containing SKILL.md
    is one skill; or each SKILL.md at top level (name = stem of parent).
    """
    skills: list[Skill] = []
    if not skills_dir.exists() or not skills_dir.is_dir():
        return skills
    for entry in skills_dir.iterdir():
        if entry.is_dir():
            skill_file = entry / "SKILL.md"
            name = entry.name
        elif entry.name == "SKILL.md":
            skill_file = entry
            name = entry.parent.name
        else:
            continue
        skill = load_skill(skill_file, name)
        if skill:
            skills.append(skill)
    return sorted(skills, key=lambda s: s.name.lower())


def build_skills_prompt(skills: list[Skill]) -> str:
    """
    Build a block to append to system prompt: list of skill names/descriptions
    and full content of skills that have include_in_prompt=True.
    """
    if not skills:
        return ""
    lines = ["## Available skills", ""]
    for s in skills:
        lines.append(f"- **{s.name}**: {s.description}")
    lines.append("")
    included = [s for s in skills if s.include_in_prompt]
    if included:
        lines.append("### Skill instructions (follow when relevant)")
        lines.append("")
        for s in included:
            lines.append(s.full_content())
            lines.append("")
            lines.append("---")
            lines.append("")
    return "\n".join(lines).strip()


def get_skills_dir(config: object) -> Path | None:
    """Resolve skills directory from config or CODEX_HOME env."""
    path = getattr(config, "skills", None)
    if path is not None:
        p = getattr(path, "path", None)
        if p and isinstance(p, str) and p.strip():
            expanded = os.path.expanduser(os.path.expandvars(p.strip()))
            return Path(expanded)
    codex = os.environ.get("CODEX_HOME", "").strip()
    if codex:
        return Path(codex) / "skills"
    return None
