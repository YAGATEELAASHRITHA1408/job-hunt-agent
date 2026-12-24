"""The Job record. Every job site's listing is turned into this same shape,
so the rest of the program never needs to know where a job came from."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Job:
    id: str  # unique per site, e.g. "adzuna-4412" or "remotive-1893"
    title: str
    company: str
    location: str = ""
    salary: str = ""
    posted: str = ""  # YYYY-MM-DD
    url: str = ""
    description: str = ""  # plain text, already cleaned and shortened
    source: str = ""  # "Adzuna", "Remotive" or "Sample"
    tags: list[str] = field(default_factory=list)

    # Filled in by the AI in the SCORE step
    score: int = 0
    why: str = ""
    matching_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)

    # Filled in by the WRITE step: path of the cover letter, relative to the report
    cover_letter: str = ""
