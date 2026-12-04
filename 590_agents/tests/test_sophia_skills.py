from pathlib import Path

import pytest

from agents590.sophia.skills import Skill, discover_skills, parse_frontmatter, skills_prompt


def write_skill(root: Path, name: str, description: str = "Use when testing.") -> Path:
    path = root / name / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text(f"---\nname: {name}\ndescription: {description}\n---\n\n# Body\n")
    return path


@pytest.mark.parametrize(
    "text,expected",
    [
        ("---\nname: a\ndescription: b\n---\nbody", {"name": "a", "description": "b"}),
        ('---\ndescription: "quoted: value"\n---\n', {"description": "quoted: value"}),
        ("---\nmetadata:\n  author: x\nname: a\n---\n", {"metadata": "", "name": "a"}),
        ("no frontmatter", None),
        ("---\nname: a\n", None),
    ],
)
def test_parse_frontmatter(text: str, expected: dict[str, str] | None) -> None:
    assert parse_frontmatter(text) == expected


def test_discovers_project_and_user_skills(tmp_path: Path) -> None:
    cwd, home = tmp_path / "project", tmp_path / "home"
    write_skill(cwd / ".agents/skills", "project-skill")
    write_skill(home / ".agents/skills", "user-skill")
    write_skill(home / ".claude/skills", "claude-skill")

    names = [skill.name for skill in discover_skills(cwd, home)]

    assert names == ["project-skill", "user-skill", "claude-skill"]


def test_project_skill_overrides_user_skill(tmp_path: Path) -> None:
    cwd, home = tmp_path / "project", tmp_path / "home"
    project = write_skill(cwd / ".agents/skills", "shared", "project version")
    write_skill(home / ".agents/skills", "shared", "user version")

    assert discover_skills(cwd, home) == [Skill("shared", "project version", project.resolve())]


def test_skips_skills_without_description(tmp_path: Path) -> None:
    path = tmp_path / ".agents/skills/broken/SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text("---\nname: broken\n---\n")

    assert discover_skills(tmp_path, tmp_path / "home") == []


def test_skills_prompt_lists_name_description_and_location(tmp_path: Path) -> None:
    skill = Skill("doc-header", "Use for <reports> & essays.", tmp_path / "SKILL.md")

    prompt = skills_prompt([skill])

    assert "<name>doc-header</name>" in prompt
    assert "<description>Use for &lt;reports&gt; &amp; essays.</description>" in prompt
    assert f"<location>{tmp_path / 'SKILL.md'}</location>" in prompt


def test_skills_prompt_is_empty_without_skills() -> None:
    assert skills_prompt([]) == ""
