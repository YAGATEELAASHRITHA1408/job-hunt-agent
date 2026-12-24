"""Runs the five steps in order: SEARCH -> REMEMBER -> SCORE -> WRITE -> REPORT."""

from __future__ import annotations

import argparse
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from .brain import Brain
from .config import ROOT, FatalError, Settings, load_settings
from .filters import SeenJobs, filter_by_keywords, remove_duplicates
from .models import Job
from .report import save_csv, save_html, save_letter
from .scoring import score_job, write_cover_letter
from .sources import SourceSkipped, fetch_adzuna, fetch_remotive, load_demo_jobs


def load_resume(path: Path) -> str:
    if not path.exists():
        raise FatalError(f"{path.name} is missing. Copy resume.example.txt to resume.txt and paste your resume in.")
    resume = path.read_text(encoding="utf-8-sig").strip()  # -sig also accepts files saved with a BOM
    if "PASTE YOUR RESUME HERE" in resume or len(resume) < 200:
        raise FatalError("Open resume.txt, replace the example text with your real resume, save it, and run again.")
    return resume


def search(settings: Settings, demo: bool, root: Path) -> list[Job]:
    """Step 1: collect jobs from every source that works right now."""
    if demo:
        jobs = load_demo_jobs(root / "sample_jobs.json")
        print(f"  - Demo mode: {len(jobs)} sample jobs from sample_jobs.json")
        return jobs

    jobs: list[Job] = []
    try:
        found = fetch_adzuna(settings)
        print(f"  - Adzuna: {len(found)} jobs")
        jobs += found
    except SourceSkipped as reason:
        print(f"  - Adzuna: skipped ({reason})")

    try:
        found = fetch_remotive(settings)
        print(f"  - Remotive: {len(found)} remote jobs open to your location")
        if settings.remote_title_filter:
            found, dropped = filter_by_keywords(found, settings.keywords)
            if dropped:
                print(f"  - Remotive: dropped {len(dropped)} whose title doesn't match \"{settings.keywords}\"")
        jobs += found
    except SourceSkipped as reason:
        print(f"  - Remotive: skipped ({reason})")
    return jobs


def run(settings: Settings, *, demo: bool = False, root: Path = ROOT,
        brain=None, open_browser: bool = True) -> Path | None:
    """Run the whole agent once. Returns the results folder, or None if there was nothing new."""
    resume = load_resume(root / "resume.txt")
    brain = brain or Brain(settings)
    today = datetime.now().strftime("%Y-%m-%d")

    print(f"\nJob Hunt Agent | searching for: {settings.keywords} | AI: {brain.name}\n")

    print("Step 1/5  Searching for jobs...")
    jobs = remove_duplicates(search(settings, demo, root))

    print("Step 2/5  Skipping jobs you've already seen...")
    seen = None if demo else SeenJobs(root / "data" / "seen_jobs.json")  # demo can be re-run freely
    new_jobs = [job for job in jobs if seen is None or seen.is_new(job)]
    print(f"  - {len(new_jobs)} new out of {len(jobs)} found")
    if not new_jobs:
        print("\nNo new jobs right now. Try different JOB_KEYWORDS, a wider JOB_LOCATION, or a larger MAX_DAYS_OLD.")
        return None
    if len(new_jobs) > settings.max_jobs:
        print(f"  - Scoring the first {settings.max_jobs} (change MAX_JOBS_TO_SCORE in config.env for more)")
        new_jobs = new_jobs[: settings.max_jobs]

    print(f"Step 3/5  Scoring {len(new_jobs)} jobs against your resume...")
    scored: list[Job] = []
    for number, job in enumerate(new_jobs, start=1):
        label = f"{job.title} at {job.company}"[:70]
        try:
            score_job(brain, resume, job)
        except FatalError:
            raise
        except Exception as err:  # one bad job shouldn't stop the whole run
            print(f"  [{number}/{len(new_jobs)}] {label}  -> skipped ({err.__class__.__name__})")
            continue
        scored.append(job)
        if seen is not None:
            seen.mark(job, today)
        print(f"  [{number}/{len(new_jobs)}] {label}  -> {job.score}")
    scored.sort(key=lambda j: j.score, reverse=True)

    out_dir = root / "results" / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)

    best = [j for j in scored if j.score >= settings.min_score][: settings.max_letters]
    print(f"Step 4/5  Writing cover letters for {len(best)} jobs scoring {settings.min_score}+...")
    for rank, job in enumerate(best, start=1):
        try:
            letter = write_cover_letter(brain, resume, job)
        except FatalError:
            raise
        except Exception as err:
            print(f"  - {job.title}: skipped ({err.__class__.__name__})")
            continue
        job.cover_letter = save_letter(job, letter, rank, out_dir / "cover_letters")
        print(f"  - {job.cover_letter}")

    print("Step 5/5  Saving your report...")
    letters = sum(1 for j in scored if j.cover_letter)
    summary = (f"{datetime.now():%d %b %Y, %I:%M %p} | {len(scored)} jobs scored | "
               f"{letters} cover letters | {brain.cost_summary()}")
    save_csv(scored, out_dir / "jobs.csv")
    save_html(scored, out_dir / "report.html", settings.keywords, summary)
    if seen is not None:
        seen.save()

    print(f"\nDone! {summary}")
    print(f"Your results are in: {out_dir}")
    if open_browser:
        webbrowser.open((out_dir / "report.html").as_uri())
    return out_dir


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="job_agent.py",
        description="Find jobs, score them against your resume, and draft cover letters.",
    )
    parser.add_argument("--demo", action="store_true", help="practice run using sample_jobs.json")
    parser.add_argument("--keywords", help='search for this instead of JOB_KEYWORDS, e.g. --keywords "data analyst"')
    parser.add_argument("--max-jobs", type=int, help="score at most this many new jobs this run")
    parser.add_argument("--no-open", action="store_true", help="don't open the report in your browser")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        settings = load_settings()
        if args.keywords:
            settings.keywords = args.keywords
        if args.max_jobs is not None:
            settings.max_jobs = max(1, args.max_jobs)
        run(settings, demo=args.demo, open_browser=not args.no_open)
    except FatalError as err:
        print(f"\nStopped: {err}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nStopped by you (Ctrl+C).")
        sys.exit(1)
