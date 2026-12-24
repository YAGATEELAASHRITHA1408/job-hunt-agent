"""Step 1 SEARCH: fetch listings from free job APIs and turn each one into a Job.

Each fetch function either returns a list of Jobs or raises SourceSkipped with a
plain-English reason, so one broken site never stops the whole run.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import requests

from .config import Settings, is_missing
from .models import Job

ADZUNA_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
PAGE_SIZE = 50  # Adzuna's maximum results per page
CURRENCY = {"gb": "£", "us": "$", "au": "A$", "ca": "C$", "sg": "S$", "de": "€", "fr": "€"}


class SourceSkipped(Exception):
    """A job site couldn't be used this run (no key, no internet, site error...)."""


def clean_text(raw: str | None, limit: int = 4000) -> str:
    """Turn an HTML job description into plain text, and cap its length.

    Capping keeps each AI request small (cheaper and faster); the first 4,000
    characters almost always contain the requirements.
    """
    text = re.sub(r"<(script|style).*?</\1>", " ", raw or "", flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    lines = (re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines())
    text = "\n".join(line for line in lines if line)
    return text[:limit]


def format_salary(low: float | None, high: float | None, country: str, estimated: bool = False) -> str:
    """Format a yearly salary range. Indian salaries are shown in lakhs per annum (LPA)."""
    if not low and not high:
        return ""

    if country == "in":
        def money(amount: float) -> str:
            return f"{amount / 100_000:.1f}".rstrip("0").rstrip(".")
    else:
        symbol = CURRENCY.get(country, "")

        def money(amount: float) -> str:
            return f"{symbol}{amount:,.0f}"

    if low and high and low != high:
        text = f"{money(low)} - {money(high)}"
    else:
        text = money(low or high)
    if country == "in":
        text = f"₹{text} LPA"
    return text + (" (estimated)" if estimated else "")


def fetch_adzuna(settings: Settings, pages: int = 2) -> list[Job]:
    """Jobs across India (or another country) from Adzuna. Needs a free App ID and Key."""
    if is_missing(settings.adzuna_app_id) or is_missing(settings.adzuna_app_key):
        raise SourceSkipped("add ADZUNA_APP_ID and ADZUNA_APP_KEY to config.env")

    jobs: list[Job] = []
    for page in range(1, pages + 1):
        params = {
            "app_id": settings.adzuna_app_id,
            "app_key": settings.adzuna_app_key,
            "what": settings.keywords,
            "results_per_page": PAGE_SIZE,
            "max_days_old": settings.max_days_old,
            "content-type": "application/json",
        }
        if settings.location:
            params["where"] = settings.location
        url = ADZUNA_URL.format(country=settings.country, page=page)

        try:
            resp = requests.get(url, params=params, timeout=30)
        except requests.RequestException as err:
            if jobs:
                break  # keep what page 1 gave us
            raise SourceSkipped(f"could not connect ({err.__class__.__name__}); check your internet") from err
        if resp.status_code in (401, 403):
            raise SourceSkipped("your App ID or App Key was rejected; re-copy them into config.env")
        if resp.status_code != 200:
            if jobs:
                break
            raise SourceSkipped(f"error {resp.status_code}: {resp.text[:150]}")

        results = resp.json().get("results", [])
        for r in results:
            jobs.append(Job(
                id=f"adzuna-{r.get('id')}",
                title=(r.get("title") or "").strip(),
                company=((r.get("company") or {}).get("display_name") or "Unknown company").strip(),
                location=((r.get("location") or {}).get("display_name") or "").strip(),
                salary=format_salary(r.get("salary_min"), r.get("salary_max"), settings.country,
                                     estimated=str(r.get("salary_is_predicted")) == "1"),
                posted=(r.get("created") or "")[:10],
                url=r.get("redirect_url") or "",
                description=clean_text(r.get("description")),
                source="Adzuna",
            ))
        if len(results) < PAGE_SIZE:
            break  # that was the last page
    return jobs


def fetch_remotive(settings: Settings) -> list[Job]:
    """Remote jobs from Remotive. Free and needs no key, but Remotive asks for
    only a few requests a day, and their listings must credit them (the report does)."""
    if not settings.include_remote:
        raise SourceSkipped("turned off (INCLUDE_REMOTE_JOBS=no)")
    try:
        resp = requests.get(REMOTIVE_URL, params={"search": settings.keywords, "limit": 100}, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as err:
        raise SourceSkipped(err.__class__.__name__) from err

    wanted = settings.remote_locations
    jobs: list[Job] = []
    for r in resp.json().get("jobs", []):
        where = (r.get("candidate_required_location") or "").strip()
        # Many remote jobs only hire from certain countries; keep the ones open to you.
        if wanted and where and not any(place in where.lower() for place in wanted):
            continue
        jobs.append(Job(
            id=f"remotive-{r.get('id')}",
            title=(r.get("title") or "").strip(),
            company=(r.get("company_name") or "Unknown company").strip(),
            location=f"Remote ({where})" if where else "Remote",
            salary=(r.get("salary") or "").strip(),
            posted=(r.get("publication_date") or "")[:10],
            url=r.get("url") or "",
            description=clean_text(r.get("description")),
            source="Remotive",
            tags=[str(t) for t in (r.get("tags") or [])],
        ))
    return jobs


def load_demo_jobs(path: Path) -> list[Job]:
    """The made-up practice jobs in sample_jobs.json."""
    return [Job(**item) for item in json.loads(path.read_text(encoding="utf-8"))]
