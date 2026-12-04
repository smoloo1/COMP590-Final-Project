"""Agent Skills discovery: find SKILL.md files and describe them to the model.

Follows https://agentskills.io/integrate-skills. Only each skill's name and
description go into the prompt; the model reads the full SKILL.md with its
shell tool when a task matches.
"""

from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

# Project-level directories come first so they win name collisions.
PROJECT_SKILL_DIRS = (".agents/skills", ".claude/skills")
USER_SKILL_DIRS = (".agents/skills", ".claude/skills")


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    location: Path


def parse_frontmatter(text: str) -> dict[str, str] | None:
    # Reads the simple `key: value` lines between the opening and closing
    # `---`. Nested YAML (like metadata maps) is skipped, not needed here.
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    fields: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return fields
        if line[:1].isspace() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip("\"'")
    return None


def load_skill(path: Path) -> Skill | None:
    try:
        fields = parse_frontmatter(path.read_text())
    except (OSError, UnicodeDecodeError):
        return None
    # A description is required: without it the model can't tell when to use the skill.
    if not fields or not fields.get("description"):
        return None
    name = fields.get("name") or path.parent.name
    return Skill(name=name, description=fields["description"], location=path.resolve())


def discover_skills(cwd: Path, home: Path | None = None) -> list[Skill]:
    home = Path.home() if home is None else home
    roots = [cwd / d for d in PROJECT_SKILL_DIRS] + [home / d for d in USER_SKILL_DIRS]
    skills: dict[str, Skill] = {}
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*/SKILL.md")):
            skill = load_skill(path)
            if skill is not None and skill.name not in skills:
                skills[skill.name] = skill
    return list(skills.values())


def skills_prompt(skills: list[Skill]) -> str:
    # With no skills, add nothing so the model isn't shown an empty catalog.
    if not skills:
        return ""
    entries = "\n".join(
        "  <skill>\n"
        f"    <name>{escape(skill.name)}</name>\n"
        f"    <description>{escape(skill.description)}</description>\n"
        f"    <location>{escape(str(skill.location))}</location>\n"
        "  </skill>"
        for skill in skills
    )
    return (
        "The following skills provide specialized instructions for specific tasks. "
        "When a task matches a skill's description, read the SKILL.md at the listed "
        "location with the shell tool before doing anything else, then follow it. "
        "Resolve relative paths in a skill against its directory.\n"
        f"<available_skills>\n{entries}\n</available_skills>"
    )
