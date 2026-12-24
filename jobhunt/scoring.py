"""Step 3 SCORE and Step 4 WRITE: the two prompts, and how the AI's replies are read.

The prompts are kept at the top of this file on purpose: they are the most
important "code" in the project, and the easiest part to experiment with.
"""

from __future__ import annotations

import json
import re
from string import Template

from .models import Job

# Why this prompt is written the way it is (see docs/HOW_IT_WORKS.md for more):
#  - <resume> and <job> tags keep the two documents clearly separate.
#  - A fixed rubric (90+, 70-89, ...) makes scores comparable from one job to the next.
#  - "Be honest and strict" stops the AI from rating everything as a great fit.
#  - Asking for JSON in an exact shape means the program can read the answer reliably.
SCORE_PROMPT = Template("""Here is my resume, including what kind of job I'm looking for:
<resume>
$resume
</resume>

Here is a job posting:
<job>
$job
</job>

How well does this job fit me? Be honest and strict:
90-100 = excellent fit, 70-89 = good fit worth applying, 50-69 = a stretch, below 50 = poor fit.
Consider skills, experience level, location or remote fit, salary if listed, and what I said I'm looking for.

Reply with ONLY a JSON object in exactly this shape, and nothing else:
{"score": 0, "why": "one or two short sentences", "matching_skills": ["skill"], "missing_skills": ["skill"]}""")

# Small local models sometimes wrap the JSON in chatter; one firm reminder usually fixes it.
RETRY_NOTE = ("\n\nYour previous reply could not be read as JSON. "
              "Reply with ONLY the JSON object, starting with { and ending with }.")

LETTER_PROMPT = Template("""Here is my resume:
<resume>
$resume
</resume>

Here is the job I'm applying for:
<job>
$job
</job>

Write a short cover letter (180-250 words) for this job.
- Start with "Dear Hiring Manager," and end with "Sincerely," followed by my name from the resume.
- Connect two or three specific things from my resume to what this job asks for.
- Use ONLY facts from my resume. Never invent experience, numbers, degrees or skills.
- If something is needed that my resume doesn't say, write it as [FILL IN: what is needed].
- Warm, confident, simple English. No cliches like "I am writing to express my interest".
- Plain text only: no markdown, no subject line, no address block.""")


def job_block(job: Job) -> str:
    return (
        f"Title: {job.title}\n"
        f"Company: {job.company}\n"
        f"Location: {job.location}\n"
        f"Salary: {job.salary or 'not listed'}\n"
        f"Description:\n{job.description}"
    )


def read_json(text: str) -> dict | None:
    """Pull the first {...} object out of a reply, even if there's chatter or ``` around it."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def as_list(value) -> list[str]:
    """Accept ["a", "b"] or "a, b" (small models mix them up)."""
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def as_score(value) -> int:
    """Turn 82, "82", 82.4 or "82/100" into a whole number between 0 and 100."""
    if isinstance(value, str):
        value = value.split("/")[0]
    try:
        return max(0, min(100, round(float(value))))
    except (TypeError, ValueError, OverflowError):
        return 0


def score_job(brain, resume: str, job: Job) -> Job:
    """Ask the AI how well one job fits, and store the answer on the job."""
    prompt = SCORE_PROMPT.substitute(resume=resume, job=job_block(job))
    data = read_json(brain.ask(prompt, max_tokens=500, want_json=True))
    if data is None:
        data = read_json(brain.ask(prompt + RETRY_NOTE, max_tokens=500, want_json=True))

    if data is None:
        job.score = 0
        job.why = "The AI's answer couldn't be read, so this job wasn't scored. Check it yourself."
        return job
    job.score = as_score(data.get("score"))
    job.why = str(data.get("why", "")).strip()
    job.matching_skills = as_list(data.get("matching_skills"))
    job.missing_skills = as_list(data.get("missing_skills"))
    return job


def write_cover_letter(brain, resume: str, job: Job) -> str:
    prompt = LETTER_PROMPT.substitute(resume=resume, job=job_block(job))
    return brain.ask(prompt, max_tokens=900).strip()
