"""Step 2: keyword filter, duplicate removal and the seen-jobs memory."""

import json

import pytest

from jobhunt.filters import (SeenJobs, filter_by_keywords, keyword_words, mentions_any,
                             normalize, remove_duplicates)
from tests.conftest import make_job


@pytest.mark.parametrize("keywords, expected", [
    ("python developer", ["python"]),       # "developer" says nothing on its own
    ("Data Analyst", ["data", "analyst"]),
    ("software engineer", ["software", "engineer"]),  # all generic: keep them all
    ("C++ developer", ["c++"]),
])
def test_keyword_words(keywords, expected):
    assert keyword_words(keywords) == expected


@pytest.mark.parametrize("text, words, expected", [
    ("Senior Java Engineer", ["java"], True),
    ("JavaScript Developer", ["java"], False),  # whole words only
    ("React.js Frontend Dev", ["react"], True),
    ("Remote Office Assistant", ["python"], False),
])
def test_mentions_any(text, words, expected):
    assert mentions_any(text, words) is expected


def test_keyword_filter_uses_title_and_tags():
    jobs = [
        make_job(id="1", title="Remote Office Assistant"),
        make_job(id="2", title="Backend Engineer", tags=["python", "django"]),
        make_job(id="3", title="Python Developer"),
    ]
    kept, dropped = filter_by_keywords(jobs, "python developer")
    assert [j.id for j in kept] == ["2", "3"]
    assert [j.id for j in dropped] == ["1"]


def test_normalize_ignores_case_and_punctuation():
    assert normalize("Python Developer (Remote)!") == "python developer remote"


def test_duplicates_across_sites_are_removed():
    jobs = [
        make_job(id="adzuna-1", title="Python Developer", company="Acme Ltd."),
        make_job(id="remotive-9", title="python developer", company="ACME LTD"),
        make_job(id="adzuna-2", title="Python Developer", company="Other Co"),
    ]
    assert [j.id for j in remove_duplicates(jobs)] == ["adzuna-1", "adzuna-2"]


def test_seen_jobs_survive_between_runs(tmp_path):
    path = tmp_path / "data" / "seen_jobs.json"
    job = make_job(id="remotive-1")

    first = SeenJobs(path)
    assert first.is_new(job)
    first.mark(job, "2026-12-19")
    first.save()

    second = SeenJobs(path)  # a new run reads the file again
    assert not second.is_new(job)
    assert json.loads(path.read_text()) == {"remotive-1": "2026-12-19"}


def test_damaged_memory_file_starts_fresh(tmp_path):
    path = tmp_path / "seen_jobs.json"
    path.write_text("{not json", encoding="utf-8")
    assert SeenJobs(path).ids == {}
