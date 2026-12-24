# Job Hunt AI Agent

[![tests](https://github.com/YAGATEELAASHRITHA1408/job-hunt-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/YAGATEELAASHRITHA1408/job-hunt-agent/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

A command-line AI agent for job seekers. Each run it pulls fresh listings from job APIs, scores every new job against your resume from 0 to 100 (with reasons and skill gaps), drafts cover letters for the best matches, and saves everything in a report you open in your browser.

It runs on **Claude** (best quality, about 1 US cent per run) or a **free local model through Ollama**, on Mac, Windows and Linux.

## Features

- **Two job sources:** [Adzuna](https://developer.adzuna.com) for jobs across Indian cities, [Remotive](https://remotive.com) for remote jobs open to India
- **AI match score** for every job, using a fixed rubric, with the skills you have and the ones you're missing
- **Cover letter drafts** for jobs scoring 70+, told to use only facts from your resume
- **Remembers what it has shown you**, so daily runs only show new jobs
- **Cheap filters before the AI:** unrelated remote jobs and duplicates are removed before any paid request
- **HTML report + CSV** you can sort in Excel or Numbers
- **Cost tracking:** prints real token usage and dollar cost after each Claude run
- **Demo mode** with sample jobs, so you can try it without any job-site keys
- **58 automated tests** that run offline, checked on Mac, Windows and Linux on every push

## How it works

```mermaid
flowchart LR
    A["Adzuna API<br/>jobs in India"] --> C["Same Job shape<br/>for every site"]
    B["Remotive API<br/>remote jobs"] --> C
    C --> D["Keyword filter<br/>+ remove duplicates"]
    D --> E["Skip jobs seen<br/>on earlier runs"]
    E --> F["AI scores each job<br/>0-100 vs resume"]
    F --> G["AI drafts cover letters<br/>for scores 70+"]
    G --> H["report.html<br/>jobs.csv"]
```

Each step is one small module in `jobhunt/`. **[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)** explains every design decision: how the scoring prompt is built, how the AI's reply is parsed safely, how duplicates and memory work, and the trade-offs.

## Quick start

**Mac / Linux**

```bash
git clone https://github.com/YAGATEELAASHRITHA1408/job-hunt-agent.git
cd job-hunt-agent
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp config.example.env config.env      # then add your API key or set AI_PROVIDER=ollama
cp resume.example.txt resume.txt      # then paste your resume
python job_agent.py --demo
```

**Windows (Command Prompt)**

```bat
git clone https://github.com/YAGATEELAASHRITHA1408/job-hunt-agent.git
cd job-hunt-agent
python -m venv venv && venv\Scripts\activate
pip install -r requirements.txt
copy config.example.env config.env
copy resume.example.txt resume.txt
python job_agent.py --demo
```

New to Python or the terminal? **[docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)** walks through every step, including getting API keys and installing Ollama.

## Usage

```
python job_agent.py                            real search using your config.env settings
python job_agent.py --demo                     practice run with sample_jobs.json
python job_agent.py --keywords "data analyst"  search for something else this run
python job_agent.py --max-jobs 10              score at most 10 new jobs
python job_agent.py --no-open                  don't open the report in the browser
```

Main settings in `config.env`:

| Setting | What it does | Default |
|---|---|---|
| `AI_PROVIDER` | `claude` or `ollama` | `claude` |
| `CLAUDE_MODEL` / `OLLAMA_MODEL` | Which model to use | `claude-haiku-5-5` / `llama3.2:3b` |
| `JOB_KEYWORDS` | What to search for | `python developer` |
| `JOB_LOCATION` | City for Adzuna; empty means all of India | empty |
| `REMOTE_TITLE_FILTER` | Drop remote jobs whose title doesn't match the search | `yes` |
| `MAX_JOBS_TO_SCORE` | New jobs scored per run | `25` |
| `MIN_SCORE_FOR_COVER_LETTER` | Score needed for a cover letter | `70` |

## Project structure

```
job_agent.py          entry point
jobhunt/
  config.py           settings from config.env
  models.py           the Job record every step passes along
  sources.py          SEARCH: Adzuna and Remotive APIs
  filters.py          REMEMBER: keyword filter, duplicates, seen-jobs memory
  brain.py            AI connection: Claude API or Ollama, cost tracking
  scoring.py          SCORE + WRITE: prompts and safe parsing of replies
  report.py           REPORT: HTML, CSV and cover letter files
  cli.py              runs the steps in order, command-line options
tests/                offline tests with a fake AI and fake job sites
docs/                 setup guide and design notes
sample_jobs.json      made-up jobs for demo mode
```

## Running the tests

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

The tests need no internet, API keys or Ollama: a `FakeBrain` stands in for the AI, and pytest's `monkeypatch` replaces web requests with fake job-site answers. GitHub Actions runs them on Mac, Windows and Linux after every push.

## Limitations

- AI scores are opinions, not facts. Small local models are noticeably rougher than Claude. Always read the full posting.
- Few remote jobs hire from India, so remote-only searches can be short.
- Seen-jobs memory is a JSON file, which suits hundreds of jobs. Thousands would call for SQLite.
- The agent never applies to jobs for you. That's deliberate: applications should be reviewed and sent by a person.

## Responsible use

The agent only uses official, free job APIs. Scraping sites like LinkedIn or Naukri breaks their terms of use. Remotive asks for only a few requests a day and for listings to credit them, which the report does. Keep `config.env` and `resume.txt` private; both are in `.gitignore`.

Job data from [Adzuna](https://www.adzuna.in) and [Remotive](https://remotive.com).
