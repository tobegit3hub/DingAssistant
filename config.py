"""Configuration loading for DingAssistant."""

import json
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Default paths
CLAUDE_JSON_PATH = Path.home() / ".claude.json"
SETTINGS_PATH = Path.home() / ".claude" / "settings.json"
SKILL_DIRS = [
    Path.home() / ".claude" / "skills",
    Path.home() / ".claude" / "plugins" / "cache",
]


@dataclass
class SkillInfo:
    name: str
    description: str


@dataclass
class AppConfig:
    client_id: str
    client_secret: str
    mcp_servers: dict = field(default_factory=dict)
    model: str | None = None
    skills: list[SkillInfo] = field(default_factory=list)
    system_prompt: str = ""


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.debug("Could not read %s: %s", path, e)
        return None


def _discover_skills() -> list[SkillInfo]:
    """Find SKILL.md files and extract name + description from YAML frontmatter."""
    skills: list[SkillInfo] = []
    for base_dir in SKILL_DIRS:
        if not base_dir.exists():
            continue
        for skill_file in base_dir.rglob("SKILL.md"):
            text = skill_file.read_text(encoding="utf-8", errors="ignore")
            # Parse YAML frontmatter between --- delimiters
            match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
            if not match:
                continue
            frontmatter = match.group(1)
            name = ""
            description = ""
            for line in frontmatter.splitlines():
                if line.startswith("name:"):
                    name = line.split(":", 1)[1].strip()
                elif line.startswith("description:"):
                    description = line.split(":", 1)[1].strip()
            if name:
                skills.append(SkillInfo(name=name, description=description))
                logger.debug("Discovered skill: %s", name)
    return skills


def _build_system_prompt(skills: list[SkillInfo]) -> str:
    """Build system prompt incorporating discovered skills."""
    parts = [
        "You are Claude, an AI assistant integrated into a DingTalk chatbot.",
        "Answer user questions helpfully and concisely.",
        "Format responses in Markdown when appropriate.",
    ]
    if skills:
        parts.append("\nYou have access to the following skills:")
        for s in skills:
            desc = f" - {s.description}" if s.description else ""
            parts.append(f"- **{s.name}**{desc}")
    return "\n".join(parts)


def load_config() -> AppConfig:
    """Load all configuration from environment and config files."""
    load_dotenv()

    client_id = os.getenv("CLIENT_ID", "")
    client_secret = os.getenv("CLIENT_SECRET", "")

    # Load global config from ~/.claude.json (MCP servers + model)
    mcp_servers: dict = {}
    model = None
    claude_json = _read_json(CLAUDE_JSON_PATH)
    if claude_json:
        mcp_servers = claude_json.get("mcpServers", {})
        if "model" not in claude_json:
            # Fall back to ~/.claude/settings.json for model
            settings = _read_json(SETTINGS_PATH)
            if settings:
                model = settings.get("model")
        else:
            model = claude_json.get("model")

    # Skills
    skills = _discover_skills()

    # System prompt
    system_prompt = _build_system_prompt(skills)

    config = AppConfig(
        client_id=client_id,
        client_secret=client_secret,
        mcp_servers=mcp_servers,
        model=model,
        skills=skills,
        system_prompt=system_prompt,
    )
    logger.info(
        "Config loaded: model=%s, mcp_servers=%d, skills=%d",
        config.model,
        len(config.mcp_servers),
        len(config.skills),
    )
    return config
