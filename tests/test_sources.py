"""Step 1 SEARCH: parsing the job sites' answers, with fake responses instead of the internet."""

import pytest
import requests

from jobhunt import sources
from jobhunt.config import Settings
from jobhunt.sources import SourceSkipped, clean_text, fetch_adzuna, fetch_remotive, format_salary


class FakeResponse:
    def __init__(self, data, status=200):
        self._data, self.status_code, self.text = data, status, str(data)

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(self.status_code)


def adzuna_result(i):
    return {"id": i, "title": f"Python Developer {i}", "company": {"display_name": "Acme"},
            "location": {"display_name": "Pune"}, "salary_min": 450000, "salary_max": 700000,
            "salary_is_predicted": "1", "created": "2026-12-18T10:00:00Z",
            "redirect_url": f"https://adzuna.example/{i}", "description": "Build <b>APIs</b> &amp; more"}


def test_clean_text_strips_html_and_entities():
    raw = "<p>Python &amp; SQL</p><script>alert(1)</script><ul><li>Remote</li></ul>"
    assert clean_text(raw) == "Python & SQL\nRemote"


def test_clean_text_caps_length():
    assert len(clean_text("x" * 10_000)) == 4000


@pytest.mark.parametrize("low, high, country, expected", [
    (450000, 700000, "in", "₹4.5 - 7 LPA"),
    (600000, 600000, "in", "₹6 LPA"),
    (None, None, "in", ""),
    (30000, 40000, "gb", "£30,000 - £40,000"),
])
def test_format_salary(low, high, country, expected):
    assert format_salary(low, high, country) == expected


def test_adzuna_needs_keys():
    with pytest.raises(SourceSkipped, match="ADZUNA_APP_ID"):
        fetch_adzuna(Settings())


def test_adzuna_reads_two_pages(monkeypatch):
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append((url, params))
        page = int(url.rsplit("/", 1)[1])
        count = 50 if page == 1 else 3  # a short second page means "no more pages"
        return FakeResponse({"results": [adzuna_result(page * 100 + i) for i in range(count)]})

    monkeypatch.setattr(sources.requests, "get", fake_get)
    jobs = fetch_adzuna(Settings(adzuna_app_id="id", adzuna_app_key="key", location="Pune"))

    assert len(jobs) == 53
    assert calls[0][0] == "https://api.adzuna.com/v1/api/jobs/in/search/1"
    assert calls[0][1]["where"] == "Pune"
    assert jobs[0].salary == "₹4.5 - 7 LPA (estimated)"
    assert jobs[0].description == "Build APIs & more"
    assert jobs[0].id == "adzuna-100"


def test_adzuna_bad_key_is_a_clear_message(monkeypatch):
    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: FakeResponse({}, status=401))
    with pytest.raises(SourceSkipped, match="rejected"):
        fetch_adzuna(Settings(adzuna_app_id="id", adzuna_app_key="key"))


def test_remotive_keeps_only_jobs_open_to_your_location(monkeypatch):
    listings = {"jobs": [
        {"id": 1, "title": "Python Engineer", "company_name": "WorldCo",
         "candidate_required_location": "Worldwide", "tags": ["python"], "description": "<p>Hi</p>"},
        {"id": 2, "title": "Python Engineer", "company_name": "UsCo",
         "candidate_required_location": "USA Only", "description": ""},
        {"id": 3, "title": "Python Dev", "company_name": "AsiaCo",
         "candidate_required_location": "APAC", "description": ""},
    ]}
    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: FakeResponse(listings))
    jobs = fetch_remotive(Settings())

    assert [j.company for j in jobs] == ["WorldCo", "AsiaCo"]
    assert jobs[0].location == "Remote (Worldwide)"
    assert jobs[0].tags == ["python"]


def test_remotive_network_error_skips_instead_of_crashing(monkeypatch):
    def broken(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(sources.requests, "get", broken)
    with pytest.raises(SourceSkipped):
        fetch_remotive(Settings())
