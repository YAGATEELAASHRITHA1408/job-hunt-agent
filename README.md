# Job Hunt AI Agent: beginner setup guide for Mac

This little program is an **AI agent**: you give it a goal ("find me Python developer jobs that fit my resume") and it works through the steps by itself.

Every time you run it, it:

1. **Searches** job sites for fresh listings (Adzuna for jobs across India, Remotive for remote jobs)
2. **Remembers** which jobs it already showed you, so you only see new ones
3. **Scores** each job against your resume from 0 to 100, with reasons and missing skills
4. **Writes** a first-draft cover letter for your best matches
5. **Reports** everything in a page that opens in your browser, plus a spreadsheet

It does **not** apply to jobs for you. You read the report, edit the letters, and apply yourself. That keeps you in control and keeps your accounts safe.

Plan on about 30–45 minutes the first time.

---

## What's in this folder

| File | What it is | Do you edit it? |
|---|---|---|
| `job_agent.py` | The agent's code | No (but read it! It has lots of comments) |
| `config.env` | Your settings and secret keys | **Yes** |
| `resume.txt` | Your resume + what kind of job you want | **Yes** |
| `sample_jobs.json` | 6 made-up jobs for a practice run | No |
| `requirements.txt` | List of Python add-ons the agent needs | No |

> **Downloaded this project from GitHub?** `config.env` and `resume.txt` are kept off GitHub because they hold private information. Create your own copies from the blank templates by running these inside the project folder:
> ```bash
> cp config.example.env config.env
> cp resume.example.txt resume.txt
> ```

---

## Step 1: Open Terminal

Terminal is where you type commands to your Mac.

Press **Cmd + Space**, type **Terminal**, press **Enter**. A window with a blinking cursor opens. Keep it open for the next steps.

> Tip: in this guide, grey boxes like the one below are commands. Copy one line at a time, paste it into Terminal with **Cmd + V**, and press **Enter**.

## Step 2: Check you have Python 3.10 or newer

```bash
python3 --version
```

- If you see `Python 3.10` or a higher number (3.11, 3.12, 3.13 …), you're good. Go to Step 3.
- If you see `3.9` or lower, `command not found`, or a pop-up asking to install "command line developer tools": go to **https://www.python.org/downloads/**, click the big yellow **Download Python** button, open the downloaded file and click through the installer. Then **quit Terminal (Cmd + Q), open it again**, and re-run `python3 --version`.

## Step 3: Install a code editor (recommended)

You'll need to edit two text files. **VS Code** (free) is the easiest: https://code.visualstudio.com → Download for Mac → drag it into Applications.

> Don't want to install anything? TextEdit works too, but first choose **Format → Make Plain Text** in TextEdit, or it will break the files.

## Step 4: Put the project folder in Documents

1. Double-click `job-hunt-agent.zip` in your Downloads folder to unzip it.
2. Drag the `job-hunt-agent` folder into your **Documents** folder.
3. In Terminal, go into that folder:

```bash
cd ~/Documents/job-hunt-agent
```

Check you're in the right place:

```bash
ls
```

You should see `job_agent.py`, `config.env`, `resume.txt` and the other files.

## Step 5: Create a "virtual environment" and install the add-ons

A virtual environment is a private box of Python add-ons just for this project, so it can't mess up anything else on your Mac.

```bash
python3 -m venv venv
```

```bash
source venv/bin/activate
```

You'll now see **`(venv)`** at the start of the Terminal line. That means the box is switched on.

```bash
pip install -r requirements.txt
```

Wait until it finishes (about a minute).

> **Important:** every time you open a new Terminal window to use the agent, run these two lines first:
> ```bash
> cd ~/Documents/job-hunt-agent
> source venv/bin/activate
> ```

## Step 6: Give the agent an AI "brain"

Pick **one** option.

### Option A: Claude API (recommended: best results)

1. Go to **https://platform.claude.com** and create an account.
2. Add credits on the **Billing** page. The minimum is **US $5**, and there's no free tier. With the default cheap model (`claude-haiku-5-5`), one run of 25 jobs + 5 cover letters costs roughly **1–2 US cents**, so $5 lasts a long time.
3. Create an API key (guide: https://platform.claude.com/docs/en/get-api-key). It starts with `sk-ant-`. **Copy it straight away**: it's only shown once.
4. Open `config.env` in your editor and paste the key after `ANTHROPIC_API_KEY=` (replace the `paste-your-claude-key-here` text). Save.

> Treat this key like a password. Never post it online or share screenshots of `config.env`. If it leaks, delete it in the Console and make a new one.

### Option B: Ollama (free, runs on your Mac)

Slower, and the scores and letters are noticeably weaker, but it costs nothing. Works best on an Apple Silicon Mac (M1 or newer).

1. Download Ollama from **https://ollama.com/download**, install it, and open the Ollama app.
2. In Terminal, download a small model (about 2 GB):
   ```bash
   ollama pull llama3.2:3b
   ```
3. In `config.env`, change `AI_PROVIDER=claude` to `AI_PROVIDER=ollama`. Save.

## Step 7: Add your resume

Open `resume.txt` in your editor.

1. Edit the **WHAT I'M LOOKING FOR** lines (roles, experience level, cities, salary, deal-breakers). The AI uses these when scoring, so be specific.
2. Delete the `PASTE YOUR RESUME HERE` line and the note under it, then paste your full resume text. (Open your resume PDF, **Cmd + A** to select all, **Cmd + C** to copy, then **Cmd + V** in `resume.txt`.)
3. Save.

## Step 8: Practice run with sample jobs

This uses 6 made-up jobs, so you don't need any job-site keys yet:

```bash
python job_agent.py --demo
```

You'll watch it work through the 5 steps, and a report opens in your browser. The sales job and the senior Go job should score low; the junior Python jobs should score high if your resume is Python-related. If you got here, your agent works.

## Step 9: Get free Adzuna keys for real jobs

1. Go to **https://developer.adzuna.com** and register (free, no card needed).
2. Your dashboard shows an **Application ID** and an **Application Key**.
3. Paste them into `config.env` after `ADZUNA_APP_ID=` and `ADZUNA_APP_KEY=`. Save.

(Remote jobs from Remotive need no key. They're on by default.)

## Step 10: Set your search and run it for real

In `config.env`, change:

- `JOB_KEYWORDS=` to the role you want, e.g. `data analyst`, `react developer`, `digital marketing`
- `JOB_LOCATION=` to a city like `Bangalore`, or leave it empty for all of India

Save, then run:

```bash
python job_agent.py
```

Your results are saved in the `results` folder, in a new sub-folder for each run:

- `report.html`: the page that opens in your browser (click job titles to see the posting)
- `jobs.csv`: open with Numbers or Excel to sort and filter
- `cover_letters/`: one draft per top job

Run it again tomorrow and it will only show you jobs it hasn't shown you before.

---

## Using it day to day

```bash
cd ~/Documents/job-hunt-agent
source venv/bin/activate
python job_agent.py
```

Then:

1. Start with the highest scores. **Always read the full posting**: the AI is a helpful filter, not a judge.
2. Open the cover letter, fix anything marked `[FILL IN: ...]`, and make it sound like you.
3. Apply on the company's site.
4. Look at the "Missing" skills across many jobs. If the same skill keeps coming up, that's what to learn next.

To start fresh and see every job again, delete the file `data/seen_jobs.json`.

---

## How the agent works (for when you're curious)

Open `job_agent.py`. It's split into labelled sections that match the 5 steps:

- **SEARCH**: `fetch_adzuna()` and `fetch_remotive()` call the job sites' free APIs and turn each listing into the same simple shape (title, company, location, salary, description, link).
- **REMEMBER**: job IDs it has already scored are saved in `data/seen_jobs.json`.
- **The AI brain**: the `Brain` class sends a prompt to Claude (or Ollama) and returns the answer. Everything else just calls `brain.ask(...)`.
- **SCORE**: `score_job()` builds a prompt with your resume + one job, and asks for a JSON answer like `{"score": 82, "why": "...", ...}`.
- **WRITE**: `write_cover_letter()` asks for a letter and tells the AI to use only facts from your resume.
- **REPORT**: `save_csv()` and `save_html()` write the results.

A good first experiment: change the wording of the prompt in `score_job()` (for example, tell it you care most about learning opportunities) and run `--demo` again to see how the scores change.

---

## If something goes wrong

| What you see | What to do |
|---|---|
| `command not found: python3` | Install Python from python.org (Step 2), then reopen Terminal. |
| `No module named ...` or `Missing packages` | You forgot `source venv/bin/activate`. Run it, then try again. |
| `No such file or directory` | You're in the wrong folder. Run `cd ~/Documents/job-hunt-agent`. |
| `No Claude API key found` | The key isn't in `config.env`, or the file wasn't saved. |
| `Claude rejected your API key` | Copy the key again carefully (no spaces), or make a new one. |
| `out of credits` | Add credits on the Billing page at platform.claude.com. |
| `Can't reach Ollama` | Open the Ollama app, then run again. |
| `Adzuna: 0 jobs` | Try broader keywords (`python` instead of `python django developer`), an empty `JOB_LOCATION`, or a larger `MAX_DAYS_OLD`. |
| `Adzuna: your App ID or App Key was rejected` | Re-copy both values from your Adzuna dashboard. |
| `Remotive: skipped` | Their site was busy or limited you. Remotive asks people to fetch only a few times a day, so don't run the agent every few minutes. |
| SSL / certificate errors | In Finder go to Applications → Python 3.x and double-click `Install Certificates.command`. |
| Report didn't open | Open the newest folder in `results` and double-click `report.html`. |

---

## Ideas for leveling up

Once it's working, try one of these (each is a great learning project):

- **More job sources**: add another `fetch_...()` function for a site that offers an official API.
- **Resume tips**: a new step that suggests how to reword your resume bullets for each top job.
- **Application tracker**: save the jobs you apply to in a spreadsheet with dates and status.
- **Run every morning automatically** with macOS's built-in scheduler (`cron` or `launchd`).
- **Email yourself the report** each day.
- **A "real" tool-using agent**: let Claude decide what to search for next using the API's tool-use feature: https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview

## Play fair

- Use official job APIs like these. Scraping LinkedIn, Naukri and similar sites breaks their terms and can get your account banned.
- Never let any tool auto-send applications in your name. Recruiters notice generic, mass-produced applications.
- Keep `config.env` and `resume.txt` private. If you ever put this project on GitHub, the included `.gitignore` file keeps them out.
