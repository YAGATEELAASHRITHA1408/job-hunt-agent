"""
Job Hunt AI Agent (beginner edition)
====================================

Every time you run it, the agent does five things on its own:

  1. SEARCH    pulls fresh job listings from free job APIs (Adzuna India + Remotive)
  2. REMEMBER  skips jobs it has already shown you on an earlier run
  3. SCORE     asks an AI to compare each job with your resume (0-100 match score)
  4. WRITE     drafts a tailored cover letter for your best matches
  5. REPORT    saves a spreadsheet (CSV) + a clickable report and opens it in your browser

You never need to edit this file. Your settings live in config.env
and your resume lives in resume.txt.

How to run it (inside the project folder, with the virtual environment active):

    python job_agent.py          # real job search
    python job_agent.py --demo   # practice run with sample_jobs.json (no job-site keys needed)
"""

import sys

if sys.version_info < (3, 10):
    sys.exit("This project needs Python 3.10 or newer. Check with: python3 --version")

import argparse
import csv
import html
import json
import os
import re
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

try:
    import requests
    from dotenv import load_dotenv
except ImportError:
    sys.exit(
        "Missing packages. Make sure your virtual environment is active, then run:\n"
        "    pip install -r requirements.txt"
    )

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / "config.env")


class FatalError(Exception):
    """A problem the user has to fix before the agent can continue."""


# ---------------------------------------------------------------------------
# Settings (all read from config.env)
# ---------------------------------------------------------------------------

def setting(name, default=""):
    return (os.getenv(name) or default).strip()


def number_setting(name, default):
    raw = setting(name, str(default))
    try:
        return int(raw)
    except ValueError:
        raise FatalError(f"In config.env, {name} must be a whole number (you have: {raw!r}).")


def is_missing(value):
    return not value or value.lower().startswith("paste")


def load_settings():
    return {
        "ai_provider": setting("AI_PROVIDER", "claude").lower(),
        "claude_model": setting("CLAUDE_MODEL", "claude-haiku-5-5"),
        "ollama_model": setting("OLLAMA_MODEL", "llama3.2:3b"),
        "ollama_url": setting("OLLAMA_URL", "http://localhost:11434").rstrip("/"),
        "keywords": setting("JOB_KEYWORDS", "python developer"),
        "location": setting("JOB_LOCATION", ""),
        "country": setting("ADZUNA_COUNTRY", "in").lower(),
        "max_days_old": number_setting("MAX_DAYS_OLD", 7),
        "include_remote": setting("INCLUDE_REMOTE_JOBS", "yes").lower() in ("yes", "true", "1"),
        "remote_locations": [
            word.strip().lower()
            for word in setting("REMOTE_LOCATIONS", "worldwide, anywhere, india, asia, apac").split(",")
            if word.strip()
        ],
        "max_jobs": number_setting("MAX_JOBS_TO_SCORE", 25),
        "min_score": number_setting("MIN_SCORE_FOR_COVER_LETTER", 70),
        "max_letters": number_setting("MAX_COVER_LETTERS", 5),
    }


# ---------------------------------------------------------------------------
# Step 1: SEARCH for jobs
# Every source returns jobs in the same shape, so the rest of the code
# doesn't care where a job came from.
# ---------------------------------------------------------------------------

CURRENCY = {"in": "₹", "gb": "£", "us": "$", "au": "A$", "ca": "C$", "sg": "S$", "de": "€", "fr": "€"}


def clean_text(raw, limit=4000):
    """Turn an HTML job description into plain text and keep it a sensible length."""
    text = re.sub(r"<(script|style).*?</\1>", " ", raw or "", flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text[:limit]


def fetch_adzuna(cfg):
    app_id, app_key = setting("ADZUNA_APP_ID"), setting("ADZUNA_APP_KEY")
    if is_missing(app_id) or is_missing(app_key):
        print("  - Adzuna: skipped (add ADZUNA_APP_ID and ADZUNA_APP_KEY to config.env)")
        return []

    symbol = CURRENCY.get(cfg["country"], "")

    def money(amount):
        if cfg["country"] == "in":  # show Indian salaries in lakhs per annum
            return f"{amount / 100000:.1f}".rstrip("0").rstrip(".")
        return f"{symbol}{amount:,.0f}"

    jobs = []
    for page in (1, 2):  # up to 100 jobs
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "what": cfg["keywords"],
            "results_per_page": 50,
            "max_days_old": cfg["max_days_old"],
            "content-type": "application/json",
        }
        if cfg["location"]:
            params["where"] = cfg["location"]
        url = f"https://api.adzuna.com/v1/api/jobs/{cfg['country']}/search/{page}"
        try:
            resp = requests.get(url, params=params, timeout=30)
        except requests.RequestException as err:
            print(f"  - Adzuna: could not connect ({err.__class__.__name__}). Check your internet.")
            break
        if resp.status_code in (401, 403):
            print("  - Adzuna: your App ID or App Key was rejected. Re-copy them into config.env.")
            break
        if resp.status_code != 200:
            print(f"  - Adzuna: error {resp.status_code}: {resp.text[:200]}")
            break

        results = resp.json().get("results", [])
        for r in results:
            low, high = r.get("salary_min"), r.get("salary_max")
            if low and high and low != high:
                salary = f"{money(low)} - {money(high)}"
            elif low or high:
                salary = money(low or high)
            else:
                salary = ""
            if salary and cfg["country"] == "in":
                salary = f"₹{salary} LPA"
            if salary and str(r.get("salary_is_predicted")) == "1":
                salary += " (estimated)"
            jobs.append({
                "id": f"adzuna-{r.get('id')}",
                "title": (r.get("title") or "").strip(),
                "company": ((r.get("company") or {}).get("display_name") or "Unknown company").strip(),
                "location": ((r.get("location") or {}).get("display_name") or "").strip(),
                "salary": salary,
                "posted": (r.get("created") or "")[:10],
                "url": r.get("redirect_url") or "",
                "description": clean_text(r.get("description")),
                "source": "Adzuna",
            })
        if len(results) < 50:
            break

    print(f"  - Adzuna: {len(jobs)} jobs")
    return jobs


def fetch_remotive(cfg):
    # Remotive is free and needs no key, but asks you to fetch at most
    # a few times a day and to credit them (the report links back to them).
    if not cfg["include_remote"]:
        return []
    try:
        resp = requests.get(
            "https://remotive.com/api/remote-jobs",
            params={"search": cfg["keywords"], "limit": 100},
            timeout=30,
        )
        resp.raise_for_status()
    except requests.RequestException as err:
        print(f"  - Remotive: skipped ({err.__class__.__name__})")
        return []

    wanted = cfg["remote_locations"]
    jobs = []
    for r in resp.json().get("jobs", []):
        where = (r.get("candidate_required_location") or "").strip()
        # Many remote jobs only hire in certain countries; keep the ones open to you.
        if wanted and where and not any(word in where.lower() for word in wanted):
            continue
        jobs.append({
            "id": f"remotive-{r.get('id')}",
            "title": (r.get("title") or "").strip(),
            "company": (r.get("company_name") or "Unknown company").strip(),
            "location": f"Remote ({where})" if where else "Remote",
            "salary": (r.get("salary") or "").strip(),
            "posted": (r.get("publication_date") or "")[:10],
            "url": r.get("url") or "",
            "description": clean_text(r.get("description")),
            "source": "Remotive",
        })
    print(f"  - Remotive: {len(jobs)} remote jobs open to your location")
    return jobs


def fetch_demo_jobs():
    path = HERE / "sample_jobs.json"
    jobs = json.loads(path.read_text(encoding="utf-8"))
    print(f"  - Demo mode: {len(jobs)} sample jobs from sample_jobs.json")
    return jobs


# ---------------------------------------------------------------------------
# Step 2: REMEMBER which jobs you've already seen
# ---------------------------------------------------------------------------

SEEN_FILE = HERE / "data" / "seen_jobs.json"


def load_seen():
    if SEEN_FILE.exists():
        try:
            return json.loads(SEEN_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_seen(seen):
    SEEN_FILE.parent.mkdir(exist_ok=True)
    SEEN_FILE.write_text(json.dumps(seen, indent=2), encoding="utf-8")


def remove_duplicates(jobs):
    unique, keys = [], set()
    for job in jobs:
        key = (job["title"].lower(), job["company"].lower())
        if key not in keys:
            keys.add(key)
            unique.append(job)
    return unique


# ---------------------------------------------------------------------------
# The AI "brain": one function the rest of the code calls, whichever AI you chose
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are a careful, honest career assistant helping a job seeker in India. "
    "You only use facts that are in the candidate's resume and never invent "
    "experience, skills, degrees, companies or numbers."
)

# US dollars per million tokens, from https://platform.claude.com/docs/en/about-claude/pricing
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


class Brain:
    def __init__(self, cfg):
        self.cfg = cfg
        self.provider = cfg["ai_provider"]
        self.input_tokens = 0
        self.output_tokens = 0
        self.client = None

        if self.provider == "claude":
            if is_missing(setting("ANTHROPIC_API_KEY")):
                raise FatalError(
                    "No Claude API key found. Paste it into config.env as ANTHROPIC_API_KEY=...\n"
                    "(Or set AI_PROVIDER=ollama to use a free local model instead.)"
                )
            try:
                import anthropic
            except ImportError:
                raise FatalError("The 'anthropic' package is missing. Run: pip install -r requirements.txt")
            self.anthropic = anthropic
            self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY automatically
        elif self.provider != "ollama":
            raise FatalError("In config.env, AI_PROVIDER must be either claude or ollama.")

    def ask(self, prompt, max_tokens=700, want_json=False):
        if self.provider == "ollama":
            return self._ask_ollama(prompt, want_json)
        return self._ask_claude(prompt, max_tokens)

    def _ask_claude(self, prompt, max_tokens):
        anthropic = self.anthropic
        try:
            message = self.client.messages.create(
                model=self.cfg["claude_model"],
                max_tokens=max_tokens,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.AuthenticationError:
            raise FatalError("Claude rejected your API key. Create a new key and paste it into config.env.")
        except anthropic.APIConnectionError:
            raise FatalError("Couldn't reach Claude. Check your internet connection and try again.")
        except anthropic.NotFoundError:
            raise FatalError(f"Claude doesn't know the model '{self.cfg['claude_model']}'. Check CLAUDE_MODEL in config.env.")
        except anthropic.APIStatusError as err:
            if "credit" in str(err).lower():
                raise FatalError("Your Claude account is out of credits. Add credits under Billing at platform.claude.com.")
            raise
        self.input_tokens += message.usage.input_tokens
        self.output_tokens += message.usage.output_tokens
        return "".join(block.text for block in message.content if block.type == "text")

    def _ask_ollama(self, prompt, want_json):
        body = {
            "model": self.cfg["ollama_model"],
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
        }
        if want_json:
            body["format"] = "json"
        try:
            resp = requests.post(f"{self.cfg['ollama_url']}/api/chat", json=body, timeout=600)
        except requests.ConnectionError:
            raise FatalError("Can't reach Ollama. Open the Ollama app (or run: ollama serve) and try again.")
        if resp.status_code == 404:
            raise FatalError(f"Ollama doesn't have the model '{self.cfg['ollama_model']}'. Run: ollama pull {self.cfg['ollama_model']}")
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    def cost_summary(self):
        if self.provider != "claude":
            return "AI cost: free (local Ollama model)"
        total = self.input_tokens + self.output_tokens
        price = PRICES.get(self.cfg["claude_model"])
        if not price:
            return f"AI usage: {total:,} tokens"
        dollars = (self.input_tokens * price[0] + self.output_tokens * price[1]) / 1_000_000
        return f"AI usage: {total:,} tokens, about ${dollars:.3f} (US dollars)"


# ---------------------------------------------------------------------------
# Step 3: SCORE each job against your resume
# ---------------------------------------------------------------------------

def job_block(job):
    return (
        f"Title: {job['title']}\n"
        f"Company: {job['company']}\n"
        f"Location: {job['location']}\n"
        f"Salary: {job['salary'] or 'not listed'}\n"
        f"Description:\n{job['description']}"
    )


def read_json(text):
    """Pull the first {...} object out of the AI's reply."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def as_list(value):
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def score_job(brain, resume, job):
    prompt = f"""Here is my resume, including what kind of job I'm looking for:
<resume>
{resume}
</resume>

Here is a job posting:
<job>
{job_block(job)}
</job>

How well does this job fit me? Be honest and strict:
90-100 = excellent fit, 70-89 = good fit worth applying, 50-69 = a stretch, below 50 = poor fit.
Consider skills, experience level, location or remote fit, salary if listed, and what I said I'm looking for.

Reply with ONLY a JSON object in exactly this shape, and nothing else:
{{"score": 0, "why": "one or two short sentences", "matching_skills": ["skill"], "missing_skills": ["skill"]}}"""

    reply = brain.ask(prompt, max_tokens=500, want_json=True)
    data = read_json(reply)
    if not data:
        return {"score": 0, "why": "The AI's answer couldn't be read, so this job wasn't scored.",
                "matching_skills": [], "missing_skills": []}
    try:
        score = max(0, min(100, int(float(data.get("score", 0)))))
    except (TypeError, ValueError):
        score = 0
    return {
        "score": score,
        "why": str(data.get("why", "")).strip(),
        "matching_skills": as_list(data.get("matching_skills")),
        "missing_skills": as_list(data.get("missing_skills")),
    }


# ---------------------------------------------------------------------------
# Step 4: WRITE cover letters for the best matches
# ---------------------------------------------------------------------------

def write_cover_letter(brain, resume, job):
    prompt = f"""Here is my resume:
<resume>
{resume}
</resume>

Here is the job I'm applying for:
<job>
{job_block(job)}
</job>

Write a short cover letter (180-250 words) for this job.
- Start with "Dear Hiring Manager," and end with "Sincerely," followed by my name from the resume.
- Connect two or three specific things from my resume to what this job asks for.
- Use ONLY facts from my resume. Never invent experience, numbers, degrees or skills.
- If something is needed that my resume doesn't say, write it as [FILL IN: what is needed].
- Warm, confident, simple English. No cliches like "I am writing to express my interest".
- Plain text only: no markdown, no subject line, no address block."""
    return brain.ask(prompt, max_tokens=900).strip()


# ---------------------------------------------------------------------------
# Step 5: REPORT (CSV spreadsheet + HTML page)
# ---------------------------------------------------------------------------

def safe_filename(text, limit=60):
    text = re.sub(r"[^\w .-]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()[:limit] or "job"


def save_csv(jobs, path):
    columns = ["score", "title", "company", "location", "salary", "posted", "source",
               "why", "matching_skills", "missing_skills", "cover_letter", "url"]
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig opens cleanly in Excel/Numbers
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for job in jobs:
            row = dict(job)
            row["matching_skills"] = ", ".join(job["matching_skills"])
            row["missing_skills"] = ", ".join(job["missing_skills"])
            writer.writerow(row)


def badge_color(score):
    if score >= 80:
        return "#1a7f37"
    if score >= 65:
        return "#9a6700"
    return "#8c959f"


def save_html(jobs, path, cfg, summary):
    esc = html.escape
    rows = []
    for job in jobs:
        letter = (f'<a href="{esc(quote(job["cover_letter"]))}" target="_blank">Open letter</a>'
                  if job.get("cover_letter") else "")
        title = (f'<a href="{esc(job["url"])}" target="_blank" rel="noopener">{esc(job["title"])}</a>'
                 if job["url"] else esc(job["title"]))
        rows.append(f"""
        <tr>
          <td><span class="badge" style="background:{badge_color(job['score'])}">{job['score']}</span></td>
          <td><strong>{title}</strong><br><span class="muted">{esc(job['company'])}</span></td>
          <td>{esc(job['location'])}<br><span class="muted">{esc(job['salary'])}</span></td>
          <td>{esc(job['why'])}
              <div class="skills"><span class="good">Have:</span> {esc(', '.join(job['matching_skills']) or '-')}</div>
              <div class="skills"><span class="gap">Missing:</span> {esc(', '.join(job['missing_skills']) or '-')}</div></td>
          <td>{letter}</td>
          <td class="muted">{esc(job['source'])}<br>{esc(job['posted'])}</td>
        </tr>""")

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Job matches: {esc(cfg['keywords'])}</title>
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
<h1>Job matches for "{esc(cfg['keywords'])}"</h1>
<div class="muted">{esc(summary)}</div>
<table>
  <tr><th>Match</th><th>Job</th><th>Where / pay</th><th>Why it fits (or doesn't)</th><th>Cover letter</th><th>Source</th></tr>
  {''.join(rows) if rows else '<tr><td colspan="6">No new jobs this time.</td></tr>'}
</table>
<p class="muted">Job data from <a href="https://www.adzuna.in">Adzuna</a> and
<a href="https://remotive.com">Remotive</a>. AI scores are a guide, not a verdict: always read the full posting.</p>
</body></html>"""
    path.write_text(page, encoding="utf-8")


# ---------------------------------------------------------------------------
# Main: run the five steps in order
# ---------------------------------------------------------------------------

def load_resume():
    path = HERE / "resume.txt"
    if not path.exists():
        raise FatalError("resume.txt is missing. Create it in the project folder and paste your resume into it.")
    resume = path.read_text(encoding="utf-8").strip()
    if "PASTE YOUR RESUME HERE" in resume or len(resume) < 200:
        raise FatalError("Open resume.txt, replace the example text with your real resume, save it, and run again.")
    return resume


def run(demo=False):
    cfg = load_settings()
    resume = load_resume()
    brain = Brain(cfg)
    ai_name = cfg["claude_model"] if brain.provider == "claude" else f"Ollama {cfg['ollama_model']}"

    print(f"\nJob Hunt Agent | searching for: {cfg['keywords']} | AI: {ai_name}\n")

    # 1. SEARCH
    print("Step 1/5  Searching for jobs...")
    if demo:
        jobs = fetch_demo_jobs()
    else:
        jobs = fetch_adzuna(cfg) + fetch_remotive(cfg)
    jobs = remove_duplicates(jobs)

    # 2. REMEMBER
    print("Step 2/5  Skipping jobs you've already seen...")
    seen = {} if demo else load_seen()
    new_jobs = [job for job in jobs if job["id"] not in seen]
    print(f"  - {len(new_jobs)} new out of {len(jobs)} found")
    if not new_jobs:
        print("\nNo new jobs right now. Try different JOB_KEYWORDS, a wider JOB_LOCATION, or a larger MAX_DAYS_OLD.")
        return
    if len(new_jobs) > cfg["max_jobs"]:
        print(f"  - Scoring the first {cfg['max_jobs']} (change MAX_JOBS_TO_SCORE in config.env for more)")
        new_jobs = new_jobs[: cfg["max_jobs"]]

    # 3. SCORE
    print(f"Step 3/5  Scoring {len(new_jobs)} jobs against your resume...")
    scored = []
    for number, job in enumerate(new_jobs, start=1):
        label = f"{job['title']} at {job['company']}"[:70]
        try:
            job.update(score_job(brain, resume, job))
        except FatalError:
            raise
        except Exception as err:  # one bad job shouldn't stop the whole run
            print(f"  [{number}/{len(new_jobs)}] {label}  -> skipped ({err.__class__.__name__})")
            continue
        job["cover_letter"] = ""
        scored.append(job)
        print(f"  [{number}/{len(new_jobs)}] {label}  -> {job['score']}")
        if not demo:
            seen[job["id"]] = datetime.now().strftime("%Y-%m-%d")

    scored.sort(key=lambda j: j["score"], reverse=True)

    # Output folder for this run, e.g. results/2026-12-19_093015
    out_dir = HERE / "results" / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    letters_dir = out_dir / "cover_letters"
    letters_dir.mkdir(parents=True, exist_ok=True)

    # 4. WRITE
    best = [j for j in scored if j["score"] >= cfg["min_score"]][: cfg["max_letters"]]
    print(f"Step 4/5  Writing cover letters for {len(best)} jobs scoring {cfg['min_score']}+...")
    for rank, job in enumerate(best, start=1):
        try:
            letter = write_cover_letter(brain, resume, job)
        except FatalError:
            raise
        except Exception as err:
            print(f"  - {job['title']}: skipped ({err.__class__.__name__})")
            continue
        name = f"{rank:02d} {safe_filename(job['company'], 30)} - {safe_filename(job['title'], 40)}.txt"
        header = f"{job['title']} at {job['company']}\n{job['url']}\n\n"
        (letters_dir / name).write_text(header + letter + "\n", encoding="utf-8")
        job["cover_letter"] = f"cover_letters/{name}"
        print(f"  - {name}")

    # 5. REPORT
    print("Step 5/5  Saving your report...")
    summary = (f"{datetime.now():%d %b %Y, %I:%M %p} | {len(scored)} jobs scored | "
               f"{len(best)} cover letters | {brain.cost_summary()}")
    save_csv(scored, out_dir / "jobs.csv")
    save_html(scored, out_dir / "report.html", cfg, summary)
    if not demo:
        save_seen(seen)

    print(f"\nDone! {summary}")
    print(f"Your results are in: {out_dir}")
    webbrowser.open((out_dir / "report.html").as_uri())


def main():
    parser = argparse.ArgumentParser(description="Find jobs, score them against your resume, and draft cover letters.")
    parser.add_argument("--demo", action="store_true", help="practice run using sample_jobs.json")
    args = parser.parse_args()
    try:
        run(demo=args.demo)
    except FatalError as err:
        print(f"\nStopped: {err}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nStopped by you (Ctrl+C).")
        sys.exit(1)


if __name__ == "__main__":
    main()
