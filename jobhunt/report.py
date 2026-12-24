"""Step 5 REPORT: save the results as a CSV spreadsheet, an HTML page and cover letter files."""

from __future__ import annotations

import csv
import html
import re
from pathlib import Path
from urllib.parse import quote

from .models import Job

CSV_COLUMNS = ["score", "title", "company", "location", "salary", "posted", "source",
               "why", "matching_skills", "missing_skills", "cover_letter", "url"]


def safe_filename(text: str, limit: int = 60) -> str:
    """Keep only characters that are safe in file names on Mac, Windows and Linux."""
    text = re.sub(r"[^\w .-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip(" .")[:limit].strip() or "job"


def save_letter(job: Job, letter: str, rank: int, letters_dir: Path) -> str:
    """Write one cover letter file and return its path relative to the report."""
    letters_dir.mkdir(parents=True, exist_ok=True)
    name = f"{rank:02d} {safe_filename(job.company, 30)} - {safe_filename(job.title, 40)}.txt"
    header = f"{job.title} at {job.company}\n{job.url}\n\n"
    (letters_dir / name).write_text(header + letter + "\n", encoding="utf-8")
    return f"{letters_dir.name}/{name}"


def save_csv(jobs: list[Job], path: Path) -> None:
    # utf-8-sig adds a marker so Excel and Numbers show ₹ and accents correctly
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for job in jobs:
            row = {col: getattr(job, col) for col in CSV_COLUMNS}
            row["matching_skills"] = ", ".join(job.matching_skills)
            row["missing_skills"] = ", ".join(job.missing_skills)
            writer.writerow(row)


def badge_color(score: int) -> str:
    if score >= 80:
        return "#1a7f37"  # green
    if score >= 65:
        return "#9a6700"  # amber
    return "#8c959f"  # grey


def _row(job: Job) -> str:
    # Everything that came from a job site or the AI is escaped, so a listing
    # containing <script> or other HTML can't run code inside your report.
    esc = html.escape
    title = esc(job.title)
    if job.url.startswith(("https://", "http://")):
        title = f'<a href="{esc(job.url)}" target="_blank" rel="noopener">{title}</a>'
    letter = (f'<a href="{esc(quote(job.cover_letter))}" target="_blank">Open letter</a>'
              if job.cover_letter else "")
    return f"""
    <tr>
      <td><span class="badge" style="background:{badge_color(job.score)}">{job.score}</span></td>
      <td><strong>{title}</strong><br><span class="muted">{esc(job.company)}</span></td>
      <td>{esc(job.location)}<br><span class="muted">{esc(job.salary)}</span></td>
      <td>{esc(job.why)}
          <div class="skills"><span class="good">Have:</span> {esc(', '.join(job.matching_skills) or '-')}</div>
          <div class="skills"><span class="gap">Missing:</span> {esc(', '.join(job.missing_skills) or '-')}</div></td>
      <td>{letter}</td>
      <td class="muted">{esc(job.source)}<br>{esc(job.posted)}</td>
    </tr>"""


def save_html(jobs: list[Job], path: Path, keywords: str, summary: str) -> None:
    esc = html.escape
    rows = "".join(_row(job) for job in jobs) or '<tr><td colspan="6">No new jobs this time.</td></tr>'
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Job matches: {esc(keywords)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 32px; color: #1f2328; }}
  h1 {{ margin-bottom: 4px; }}
  .muted {{ color: #656d76; font-size: 13px; }}
  table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
  th, td {{ text-align: left; vertical-align: top; padding: 12px 10px; border-bottom: 1px solid #d0d7de; font-size: 14px; }}
  th {{ background: #f6f8fa; }}
  .badge {{ color: white; font-weight: 700; padding: 4px 9px; border-radius: 12px; }}
  .skills {{ margin-top: 6px; font-size: 13px; }}
  .good {{ color: #1a7f37; font-weight: 600; }}
  .gap {{ color: #cf222e; font-weight: 600; }}
  a {{ color: #0969da; }}
</style></head><body>
<h1>Job matches for "{esc(keywords)}"</h1>
<div class="muted">{esc(summary)}</div>
<table>
  <tr><th>Match</th><th>Job</th><th>Where / pay</th><th>Why it fits (or doesn't)</th><th>Cover letter</th><th>Source</th></tr>
  {rows}
</table>
<p class="muted">Job data from <a href="https://www.adzuna.in">Adzuna</a> and
<a href="https://remotive.com">Remotive</a>. AI scores are a guide, not a verdict: always read the full posting.</p>
</body></html>"""
    path.write_text(page, encoding="utf-8")
