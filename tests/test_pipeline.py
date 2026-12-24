"""The whole agent from start to finish, with a fake AI and fake job sites."""

import csv

import pytest

from jobhunt import cli
from jobhunt.config import FatalError, load_settings
from jobhunt.sources import SourceSkipped
from tests.conftest import FakeBrain, make_job


def test_demo_run_makes_a_full_report(project, settings):
    out = cli.run(settings, demo=True, root=project, brain=FakeBrain(), open_browser=False)

    assert (out / "report.html").exists()
    with (out / "jobs.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 6
    assert [int(r["score"]) for r in rows] == sorted((int(r["score"]) for r in rows), reverse=True)

    letters = sorted(p.name for p in (out / "cover_letters").iterdir())
    assert len(letters) == 2  # the 2 sample jobs with "Python" in the title score 85
    assert not (project / "data" / "seen_jobs.json").exists()  # demo runs don't touch memory


def test_second_run_only_shows_new_jobs(project, settings, monkeypatch):
    listings = [make_job(id="remotive-1", title="Python Developer"),
                make_job(id="remotive-2", title="Python Engineer", company="Other")]

    def no_adzuna(_settings):
        raise SourceSkipped("no keys in test")

    monkeypatch.setattr(cli, "fetch_adzuna", no_adzuna)
    monkeypatch.setattr(cli, "fetch_remotive", lambda _settings: list(listings))

    assert cli.run(settings, root=project, brain=FakeBrain(), open_browser=False) is not None
    # Nothing new on the second run, so no AI calls and no report
    brain = FakeBrain()
    assert cli.run(settings, root=project, brain=brain, open_browser=False) is None
    assert brain.prompts == []

    listings.append(make_job(id="remotive-3", title="Python Intern", company="New Co"))
    out = cli.run(settings, root=project, brain=FakeBrain(), open_browser=False)
    with (out / "jobs.csv").open(encoding="utf-8-sig") as f:
        assert [r["company"] for r in csv.DictReader(f)] == ["New Co"]


def test_unrelated_remote_jobs_are_never_sent_to_the_ai(project, settings, monkeypatch):
    def no_adzuna(_settings):
        raise SourceSkipped("no keys in test")

    monkeypatch.setattr(cli, "fetch_adzuna", no_adzuna)
    monkeypatch.setattr(cli, "fetch_remotive", lambda _s: [
        make_job(id="r-1", title="Remote Office Assistant"),
        make_job(id="r-2", title="Python Backend Developer"),
    ])
    brain = FakeBrain()
    cli.run(settings, root=project, brain=brain, open_browser=False)
    scored_titles = [p.split("Title: ")[1].split("\n")[0] for p in brain.prompts if "Reply with ONLY" in p]
    assert scored_titles == ["Python Backend Developer"]


def test_placeholder_resume_stops_with_a_clear_message(project, settings):
    (project / "resume.txt").write_text("MY RESUME\nPASTE YOUR RESUME HERE\n", encoding="utf-8")
    with pytest.raises(FatalError, match="replace the example text"):
        cli.run(settings, demo=True, root=project, brain=FakeBrain(), open_browser=False)


def test_bad_number_in_settings_is_explained(monkeypatch):
    monkeypatch.setenv("MAX_JOBS_TO_SCORE", "lots")
    with pytest.raises(FatalError, match="MAX_JOBS_TO_SCORE must be a whole number"):
        load_settings(env_file=None)
