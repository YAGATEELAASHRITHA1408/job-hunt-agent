"""Step 2 REMEMBER (and tidy up): cheap checks that run before any AI call.

Every job removed here is one the AI doesn't have to score, which saves time and money:
  1. keyword filter   drop remote jobs whose title has nothing to do with your search
  2. duplicates       the same job listed twice (often on two sites)
  3. seen memory      jobs already shown to you on an earlier run
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Job

# Words that appear in almost every tech job title, so on their own they say nothing
# about what the job is. "python developer" is really a search for "python".
GENERIC_WORDS = {
    "developer", "developers", "engineer", "engineers", "engineering", "software",
    "senior", "junior", "jr", "sr", "lead", "remote", "job", "jobs", "role", "roles",
    "intern", "internship", "fresher", "entry", "level", "full", "time", "part",
    "and", "or", "the", "a", "an", "of", "for", "in", "at", "with",
}


def keyword_words(keywords: str) -> list[str]:
    """The meaningful words of a search, e.g. 'python developer' -> ['python']."""
    words = re.findall(r"[a-z0-9+#.]+", keywords.lower())
    words = [w.strip(".") for w in words if w.strip(".")]
    meaningful = [w for w in words if w not in GENERIC_WORDS]
    return meaningful or words  # a search like "software engineer" keeps all its words


def mentions_any(text: str, words: list[str]) -> bool:
    """Whole-word match, so 'java' doesn't match 'javascript' but 'react' matches 'React.js'."""
    text = text.lower()
    return any(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", text) for w in words)


def filter_by_keywords(jobs: list[Job], keywords: str) -> tuple[list[Job], list[Job]]:
    """Split jobs into (kept, dropped) by whether the title or tags mention the search.

    Used for Remotive, whose own search also matches words deep in the description
    and so returns unrelated jobs (office assistants for "python developer").
    """
    words = keyword_words(keywords)
    if not words:
        return list(jobs), []
    kept, dropped = [], []
    for job in jobs:
        (kept if mentions_any(job.title + " " + " ".join(job.tags), words) else dropped).append(job)
    return kept, dropped


def normalize(text: str) -> str:
    """'Python Developer (Remote)!' -> 'python developer remote'"""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def remove_duplicates(jobs: list[Job]) -> list[Job]:
    """Keep the first copy of each (title, company) pair, ignoring case and punctuation.

    IDs can't catch these: the same job on Adzuna and Remotive has two different IDs.
    """
    unique, seen_keys = [], set()
    for job in jobs:
        key = (normalize(job.title), normalize(job.company))
        if key not in seen_keys:
            seen_keys.add(key)
            unique.append(job)
    return unique


class SeenJobs:
    """Remembers which job IDs were already scored, in data/seen_jobs.json.

    The file maps each job ID to the date it was first shown, e.g.
    {"remotive-1893": "2026-12-19"}. IDs come from the job sites and never change,
    so this is a reliable way to show you only new listings on each run.
    """

    def __init__(self, path: Path):
        self.path = path
        self.ids: dict[str, str] = self._load()

    def _load(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}  # a damaged file shouldn't stop the run; start fresh
        return data if isinstance(data, dict) else {}

    def is_new(self, job: Job) -> bool:
        return job.id not in self.ids

    def mark(self, job: Job, day: str) -> None:
        self.ids.setdefault(job.id, day)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.ids, indent=2), encoding="utf-8")
