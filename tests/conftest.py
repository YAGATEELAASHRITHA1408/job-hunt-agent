"""Shared test helpers. Every test runs offline: no API keys, no internet, no Ollama."""

import json
import shutil
from pathlib import Path

import pytest

from jobhunt.config import Settings
from jobhunt.models import Job

PROJECT = Path(__file__).resolve().parent.parent

RESUME = """WHAT I'M LOOKING FOR
- Roles: Python developer
- Location: Pune or remote

MY RESUME
Test Candidate | test@example.com | Pune
B.Tech Computer Science, 2026. Built a Flask REST API for a college library system with PostgreSQL.
Skills: Python, Flask, FastAPI, SQL, Git, pandas. Internship: 3 months writing automation scripts.
"""


class FakeBrain:
    """Stands in for Claude/Ollama. Scores jobs by their title and records every prompt."""

    name = "fake AI"

    def __init__(self, replies=None):
        self.replies = list(replies or [])  # optional scripted replies, used in order
        self.prompts = []

    def ask(self, prompt, max_tokens=700, want_json=False):
        self.prompts.append(prompt)
        if self.replies:
            return self.replies.pop(0)
        if "Reply with ONLY a JSON object" in prompt:
            title = prompt.split("<job>")[1].split("Title: ")[1].split("\n")[0]
            score = 85 if "Python" in title else 20
            return json.dumps({"score": score, "why": f"Fit for {title}.",
                               "matching_skills": ["Python"], "missing_skills": ["Docker"]})
        return "Dear Hiring Manager,\n\nTest letter.\n\nSincerely,\nTest Candidate"

    def cost_summary(self):
        return "AI cost: test"


def make_job(**overrides) -> Job:
    fields = dict(id="t-1", title="Python Developer", company="Acme", location="Pune",
                  url="https://example.com/job", description="Python and SQL.", source="Test")
    fields.update(overrides)
    return Job(**fields)


@pytest.fixture
def project(tmp_path):
    """A throwaway project folder with a resume and the sample jobs."""
    (tmp_path / "resume.txt").write_text(RESUME, encoding="utf-8")
    shutil.copy(PROJECT / "sample_jobs.json", tmp_path / "sample_jobs.json")
    return tmp_path


@pytest.fixture
def settings():
    return Settings(ai_provider="ollama", keywords="python developer", max_jobs=25,
                    min_score=70, max_letters=5)
