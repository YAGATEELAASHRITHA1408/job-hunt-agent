# How the Job Hunt Agent works

This guide explains every design decision in plain English, so you can explain the project confidently: in an interview, in a code review, or to yourself six months from now. Read it with the code open beside it.

---

## 1. The big picture

One run of `python job_agent.py` goes through five steps. Each step lives in its own file inside `jobhunt/`:

| Step | File | What it does |
|---|---|---|
| 1. SEARCH | `sources.py` | Calls the Adzuna and Remotive APIs and turns every listing into the same `Job` record (`models.py`) |
| 2. REMEMBER | `filters.py` | Drops unrelated remote jobs, removes duplicates, skips jobs shown on earlier runs |
| 3. SCORE | `scoring.py` + `brain.py` | Sends your resume and one job to the AI and reads back a score from 0 to 100 |
| 4. WRITE | `scoring.py` | Asks the AI for a cover letter for each job that scored 70 or more |
| 5. REPORT | `report.py` | Saves `report.html`, `jobs.csv` and the cover letters in a new `results/` folder |

`cli.py` runs the steps in order, and `config.py` reads your settings from `config.env`.

**Why split it like this?** Each file has one job, so each part can be read, changed and tested on its own. You could add a new job site by writing one new function in `sources.py`, without touching scoring or reporting.

---

## 2. Following one job through a run

Imagine Remotive returns two listings for the search `python developer`:

1. **"Remote Office Assistant"**: the title doesn't mention "python", so the **keyword filter** drops it. It never reaches the AI, and costs nothing.
2. **"Python Backend Developer"** at Bluepeak:
   - It isn't a duplicate, and its ID `remotive-1893` isn't in `data/seen_jobs.json`, so it's **new**.
   - `score_job()` fills the **scoring prompt** with your resume and this job, and sends it to the AI.
   - The AI replies `{"score": 82, "why": "...", "matching_skills": [...], "missing_skills": [...]}`.
   - The code reads that JSON, stores `82` on the job, and saves `remotive-1893` to memory.
   - 82 is 70 or more, so the agent asks for a **cover letter** and saves it as a `.txt` file.
   - The job appears near the top of `report.html`, with a green badge.

Tomorrow, the same listing is still on Remotive, but its ID is in memory, so it's skipped.

---

## 3. The scoring prompt, piece by piece

The prompt is at the top of `jobhunt/scoring.py`. Every part of it is there for a reason:

| Part of the prompt | Why it's there |
|---|---|
| `<resume> ... </resume>` and `<job> ... </job>` | Tags keep the two documents clearly separate, so the AI never confuses your skills with the job's requirements. |
| The resume starts with **"What I'm looking for"** | Scoring isn't only about skills. A perfect-skills job in the wrong city, or a senior role for a fresher, isn't a good fit. |
| The **rubric**: 90-100 excellent, 70-89 good, 50-69 stretch, under 50 poor | Without a fixed scale, one score of "75" can mean different things for different jobs. The rubric makes scores comparable, and it's why 70 is the cover-letter cut-off. |
| **"Be honest and strict"** | AI models tend to be agreeable and rate most jobs highly. This pushes back against that. |
| **"Consider skills, experience level, location, salary..."** | Tells the AI exactly what to weigh, so the "why" explanations stay on-topic. |
| **"Reply with ONLY a JSON object in exactly this shape"** | The program needs a number it can sort by, not a paragraph. A fixed shape means the code always knows where to find each field. |

The **system prompt** in `brain.py` adds one more rule for every request: only use facts from the resume and never invent experience. That matters most for cover letters.

### Reading the reply safely

AI replies are text, and text can be messy. `scoring.py` handles that in layers:

1. **`read_json()`** finds the first `{ ... }` in the reply with a regular expression, so a reply like ``Sure! ```json {"score": 82} ``` `` still works.
2. **`as_score()`** turns `82`, `"82"`, `82.4` or `"82/100"` into a whole number, and clamps it to 0-100.
3. **`as_list()`** accepts both `["Python", "SQL"]` and `"Python, SQL"`, because small models mix these up.
4. **Retry once**: if the reply can't be read at all, the agent asks again with a firm reminder to reply with only JSON.
5. **Fallback**: if the second reply also fails, the job gets a score of 0 and a note saying "check it yourself". The run keeps going.

With Ollama, the request also sets `"format": "json"`, which makes Ollama force its output into valid JSON.

### Why not a simple keyword count instead of AI?

A keyword count can't tell that "3+ years required" rules out a fresher, or that "Pune office, 5 days a week" doesn't fit someone who wants remote work. The AI reads the posting the way a person would. The trade-off is that its scores are opinions, which is why the report always says to read the full posting.

---

## 4. Duplicates and memory: two different problems

People often mix these up, so it's worth being precise.

### Problem 1: the same job twice in one run → `remove_duplicates()`

The same opening can appear on two sites, or twice on one site. **IDs can't catch this**, because Adzuna and Remotive give the same job different IDs (`adzuna-55` and `remotive-1893`).

So the agent compares **title + company**, after `normalize()` lowercases them and strips punctuation:

```
"Python Developer (Remote)!" at "Acme Ltd."  ->  ("python developer remote", "acme ltd")
"python developer remote"    at "ACME LTD"   ->  ("python developer remote", "acme ltd")   same key: duplicate
```

The first copy is kept.

**Trade-off:** if one company has two separate openings with exactly the same title, only one is shown. For job hunting that's acceptable, since you'd apply the same way to both.

### Problem 2: the same job on different days → `SeenJobs`

Here **IDs are the right tool**: a listing keeps the same ID on the same site from one day to the next. `data/seen_jobs.json` maps each scored job's ID to the day it was first shown:

```json
{
  "remotive-1893": "2026-12-19",
  "adzuna-4412": "2026-12-21"
}
```

At the start of each run, any job whose ID is in this file is skipped. That's what makes daily runs show only new jobs, and why you don't pay the AI to re-score the same listing.

Details worth knowing:
- A job is only remembered **after it's scored**. If scoring crashes (for example, the internet drops), the job isn't remembered, so it's tried again next run.
- **Demo mode** never reads or writes memory, so you can practise as often as you like.
- A damaged memory file is treated as empty instead of crashing the run.
- **Trade-off:** if a company deletes and re-posts a job, it gets a new ID and shows up again.

---

## 5. The keyword filter (why remote jobs are filtered before the AI)

Remotive's own search also matches words deep inside descriptions, so a search for `python developer` returned jobs like "Remote Office Assistant" and "Freelance Copywriter". Scoring those wastes time, and money if you use Claude.

`filter_by_keywords()` keeps a remote job only if its **title or tags** mention your search:

1. `keyword_words()` drops generic words: `"python developer"` becomes `["python"]`, because nearly every tech title contains "developer". If every word is generic (`"software engineer"`), it keeps them all.
2. `mentions_any()` matches **whole words**, so `java` doesn't match "JavaScript", but `react` does match "React.js".

**Trade-off:** a Python job titled just "Backend Engineer" with no tags would be dropped. You can turn the filter off with `REMOTE_TITLE_FILTER=no`. Adzuna's search is accurate, so its results aren't filtered.

This is a common pattern called **cheap filter first, expensive model second**: do the fast, free checks before calling the slow, paid AI.

---

## 6. What a run costs

With Claude Haiku 5.5, at $0.10 per million input tokens and $0.50 per million output tokens (`PRICES` in `brain.py`):

- One scoring request is about 2,500 tokens in (resume + job + instructions) and about 150 out.
- 25 jobs + 5 cover letters is about 75,000 tokens in and 5,750 out.
- 75,000 × $0.10 / 1,000,000 + 5,750 × $0.50 / 1,000,000 ≈ **$0.01**, about one US cent.

The agent counts the real tokens from each API response and prints the actual cost at the end of every run. Descriptions are capped at 4,000 characters to keep requests small.

---

## 7. Errors and safety

### Three levels of failure

| Level | Example | What happens |
|---|---|---|
| `FatalError` | No API key, Ollama not running, bad setting | Stop with a plain-English fix. No scary traceback. |
| `SourceSkipped` | No Adzuna keys, Remotive is down | Skip that site and carry on with the others. |
| One job fails | A network blip while scoring | Skip that job and carry on with the rest. |

The idea: stop only when the user has to fix something, and otherwise do as much useful work as possible.

### Keeping the report safe

Job listings come from the internet, so `report.py` treats them as untrusted:
- Every piece of text is passed through `html.escape()`, so a listing containing `<script>` shows as text and can't run code in your browser.
- Job links are only clickable if they start with `https://` or `http://`, which blocks `javascript:` links.

### Keeping secrets safe

API keys live in `config.env` and your personal details in `resume.txt`. Both are listed in `.gitignore`, so they're never uploaded to GitHub. The repository only holds blank templates (`config.example.env`, `resume.example.txt`).

---

## 8. How it's tested

The tests in `tests/` run in under a second, **without internet, API keys or Ollama**:

- **`FakeBrain`** (in `tests/conftest.py`) stands in for the AI. It returns predictable scores and records every prompt it receives, so tests can check what was sent.
- **`monkeypatch`** (a pytest feature) temporarily replaces `requests.get` and `requests.post` with fake functions that return made-up job-site answers.
- Each run uses a throwaway folder (`tmp_path`), so tests never touch your real results or memory.

What's covered: parsing both job sites, salary formatting, the keyword filter, duplicate removal, memory across runs, reading messy AI replies, the retry, HTML escaping, file names, settings errors, and full end-to-end runs.

GitHub runs the tests automatically on Mac, Windows and Linux after every push (`.github/workflows/tests.yml`). That's what the "tests" badge in the README shows.

Run them yourself:

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

---

## 9. Limitations and next steps

Being honest about limits is a strength in an interview:

- **AI scores are opinions.** The same job can score a few points differently on two runs, and small local models are rougher than Claude. The rubric and the "why" text help, but a person should still decide.
- **Few remote jobs hire from India**, so remote-only searches often return a handful of results.
- **Memory is a JSON file.** That's fine for hundreds of jobs. For thousands, a small SQLite database would be better.
- **Jobs are scored one at a time.** Sending several requests at once would make big runs faster.
- **No auto-apply, by design.** Applications should be reviewed and sent by a person.

Ideas: more job sites, a resume-tips step for each top job, an application tracker, a daily scheduled run, email delivery of the report.

---

## 10. Practice questions

Try answering these out loud in your own words before reading the hints.

1. **Walk me through what happens when you run it.**
   *Hint: the five steps; "cheap filters before the AI".*
2. **How does the AI's answer become a number your code can trust?**
   *Hint: JSON in a fixed shape, `read_json`, `as_score` clamping, retry, fallback to 0.*
3. **What if the model replies with text instead of JSON?**
   *Hint: the regex finds JSON inside chatter; one retry; then score 0 with a note.*
4. **How do you avoid showing the same job twice? Why are there two mechanisms?**
   *Hint: same run → title + company (IDs differ across sites). Different days → IDs (stable on one site).*
5. **Why is "Remote Office Assistant" never sent to the AI?**
   *Hint: Remotive's loose search, the keyword filter, generic words, whole-word matching.*
6. **How did you test code that depends on an AI and the internet?**
   *Hint: FakeBrain, monkeypatch, tmp_path, CI on three operating systems.*
7. **How much does a run cost, and how do you know?**
   *Hint: tokens × price per million; real token counts come back with each response.*
8. **How do you stop the AI from inventing things in cover letters?**
   *Hint: the system prompt, "use ONLY facts from my resume", `[FILL IN: ...]` placeholders, you review every letter.*
9. **What's the weakest part of the design?**
   *Hint: subjective scores, the title-filter trade-off, the duplicate trade-off. Say what you'd improve.*
10. **How would you handle 10,000 jobs a day?**
    *Hint: SQLite instead of JSON, parallel requests, a cheaper first-pass filter, caching scores.*

### Make it yours

The best way to understand the code is to change it. Each of these is a small, real improvement you can make and commit yourself:

- Add a `"seniority"` field to the JSON the AI returns, show it in the report, and write a test for it.
- Change the rubric so remote jobs get a bonus, run `--demo` before and after, and compare the scores.
- Add a `--min-score` command-line option in `cli.py`.
- Add a third job site with a free API as a new function in `sources.py`, plus a test that uses a fake response.
