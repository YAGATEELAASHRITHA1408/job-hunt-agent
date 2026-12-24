"""Steps 3-4: building the prompts and reading the AI's replies safely."""

import pytest

from jobhunt.scoring import as_list, as_score, read_json, score_job, write_cover_letter
from tests.conftest import RESUME, FakeBrain, make_job


@pytest.mark.parametrize("reply, expected", [
    ('{"score": 80}', {"score": 80}),
    ('Sure! Here you go:\n```json\n{"score": 80}\n```', {"score": 80}),  # chatter around it
    ("I think it's a good fit.", None),
    ('{"score": 80', None),  # cut off
    ("[1, 2, 3]", None),
])
def test_read_json(reply, expected):
    assert read_json(reply) == expected


@pytest.mark.parametrize("value, expected", [
    (82, 82), ("82", 82), (82.6, 83), ("82/100", 82), (150, 100), (-5, 0), ("high", 0), (None, 0),
])
def test_as_score(value, expected):
    assert as_score(value) == expected


def test_as_list_accepts_lists_and_comma_text():
    assert as_list(["Python", " SQL ", ""]) == ["Python", "SQL"]
    assert as_list("Docker, AWS") == ["Docker", "AWS"]
    assert as_list(None) == []


def test_prompt_contains_resume_job_and_rubric():
    brain = FakeBrain()
    score_job(brain, RESUME, make_job(title="Python Developer", description="Needs FastAPI"))
    prompt = brain.prompts[0]
    assert "<resume>" in prompt and "Flask REST API" in prompt
    assert "<job>" in prompt and "Needs FastAPI" in prompt
    assert "70-89 = good fit worth applying" in prompt


def test_score_is_stored_on_the_job():
    job = score_job(FakeBrain(), RESUME, make_job(title="Python Developer"))
    assert job.score == 85
    assert job.matching_skills == ["Python"]
    assert job.missing_skills == ["Docker"]


def test_unreadable_reply_is_retried_once():
    brain = FakeBrain(replies=["Great job, I'd say 90!", '{"score": 91, "why": "Strong fit"}'])
    job = score_job(brain, RESUME, make_job())
    assert job.score == 91
    assert len(brain.prompts) == 2
    assert "could not be read as JSON" in brain.prompts[1]


def test_two_unreadable_replies_give_score_zero_with_a_note():
    brain = FakeBrain(replies=["no idea", "still no idea"])
    job = score_job(brain, RESUME, make_job())
    assert job.score == 0
    assert "couldn't be read" in job.why


def test_cover_letter_prompt_forbids_invented_facts():
    brain = FakeBrain()
    letter = write_cover_letter(brain, RESUME, make_job())
    assert letter.startswith("Dear Hiring Manager")
    assert "Never invent" in brain.prompts[0]
