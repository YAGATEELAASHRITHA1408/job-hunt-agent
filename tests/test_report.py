"""Step 5: the CSV, the HTML report and cover letter files."""

import csv

from jobhunt.report import safe_filename, save_csv, save_html, save_letter
from tests.conftest import make_job


def test_html_report_escapes_job_text(tmp_path):
    # A listing could contain HTML; it must show as text, never run as code.
    job = make_job(title="<script>alert('x')</script>", company="Evil & Co")
    save_html([job], tmp_path / "report.html", "python", "summary")
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<script>alert" not in page
    assert "&lt;script&gt;" in page
    assert "Evil &amp; Co" in page


def test_html_report_ignores_non_web_links(tmp_path):
    job = make_job(url="javascript:alert(1)")
    save_html([job], tmp_path / "report.html", "python", "summary")
    assert "javascript:" not in (tmp_path / "report.html").read_text(encoding="utf-8")


def test_empty_report_says_so(tmp_path):
    save_html([], tmp_path / "report.html", "python", "summary")
    assert "No new jobs this time" in (tmp_path / "report.html").read_text(encoding="utf-8")


def test_csv_has_one_row_per_job(tmp_path):
    jobs = [make_job(id="1", score=90, matching_skills=["Python", "SQL"]), make_job(id="2", score=40)]
    save_csv(jobs, tmp_path / "jobs.csv")
    with (tmp_path / "jobs.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert [r["score"] for r in rows] == ["90", "40"]
    assert rows[0]["matching_skills"] == "Python, SQL"


def test_safe_filename_works_on_every_os():
    assert safe_filename('Acme: "Data/AI" <Team>?') == "Acme Data AI Team"
    assert safe_filename("...") == "job"


def test_cover_letter_file(tmp_path):
    job = make_job(title="Python Dev", company="Acme")
    relative = save_letter(job, "Dear Hiring Manager,", 1, tmp_path / "cover_letters")
    assert relative == "cover_letters/01 Acme - Python Dev.txt"
    text = (tmp_path / relative).read_text(encoding="utf-8")
    assert text.startswith("Python Dev at Acme\nhttps://example.com/job")
