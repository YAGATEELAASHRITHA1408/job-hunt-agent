"""Settings: everything you can change lives in config.env and is read into one Settings object."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# The project folder (the one that holds config.env, resume.txt, results/ ...)
ROOT = Path(__file__).resolve().parent.parent


class FatalError(Exception):
    """A problem the user must fix before the agent can continue. Shown as a friendly message."""


def is_missing(value: str) -> bool:
    """True for an empty value or one still holding the 'paste-your-...' placeholder."""
    return not value or value.strip().lower().startswith("paste")


@dataclass
class Settings:
    # The AI
    ai_provider: str = "claude"  # "claude" or "ollama"
    claude_model: str = "claude-haiku-5-5"
    anthropic_api_key: str = ""
    ollama_model: str = "llama3.2:3b"
    ollama_url: str = "http://localhost:11434"

    # Job sites
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    country: str = "in"
    include_remote: bool = True
    remote_locations: list[str] = field(
        default_factory=lambda: ["worldwide", "anywhere", "india", "asia", "apac"]
    )
    remote_title_filter: bool = True

    # What to search for
    keywords: str = "python developer"
    location: str = ""
    max_days_old: int = 7

    # How much work to do per run
    max_jobs: int = 25
    min_score: int = 70
    max_letters: int = 5


def _text(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _yes(name: str, default: str) -> bool:
    return _text(name, default).lower() in ("yes", "y", "true", "1", "on")


def _number(name: str, default: int) -> int:
    raw = _text(name, str(default))
    try:
        return int(raw)
    except ValueError:
        raise FatalError(f"In config.env, {name} must be a whole number (you have: {raw!r}).") from None


def load_settings(env_file: Path | None = ROOT / "config.env") -> Settings:
    """Read config.env (if it exists) plus any environment variables into a Settings object."""
    if env_file is not None and env_file.exists():
        load_dotenv(env_file)

    defaults = Settings()
    places = _text("REMOTE_LOCATIONS", ", ".join(defaults.remote_locations))
    settings = Settings(
        ai_provider=_text("AI_PROVIDER", defaults.ai_provider).lower(),
        claude_model=_text("CLAUDE_MODEL", defaults.claude_model),
        anthropic_api_key=_text("ANTHROPIC_API_KEY"),
        ollama_model=_text("OLLAMA_MODEL", defaults.ollama_model),
        ollama_url=_text("OLLAMA_URL", defaults.ollama_url).rstrip("/"),
        adzuna_app_id=_text("ADZUNA_APP_ID"),
        adzuna_app_key=_text("ADZUNA_APP_KEY"),
        country=_text("ADZUNA_COUNTRY", defaults.country).lower(),
        include_remote=_yes("INCLUDE_REMOTE_JOBS", "yes"),
        remote_locations=[p.strip().lower() for p in places.split(",") if p.strip()],
        remote_title_filter=_yes("REMOTE_TITLE_FILTER", "yes"),
        keywords=_text("JOB_KEYWORDS", defaults.keywords),
        location=_text("JOB_LOCATION"),
        max_days_old=_number("MAX_DAYS_OLD", defaults.max_days_old),
        max_jobs=_number("MAX_JOBS_TO_SCORE", defaults.max_jobs),
        min_score=_number("MIN_SCORE_FOR_COVER_LETTER", defaults.min_score),
        max_letters=_number("MAX_COVER_LETTERS", defaults.max_letters),
    )
    if settings.ai_provider not in ("claude", "ollama"):
        raise FatalError("In config.env, AI_PROVIDER must be either claude or ollama.")
    return settings
