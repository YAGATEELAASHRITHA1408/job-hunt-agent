# Beginner setup guide (Mac and Windows)

This guide takes you from nothing to your first job report, with every click and command spelled out. Plan on 30-45 minutes the first time. Where Mac and Windows differ, both are shown.

---

## Step 1: Install Python 3.10 or newer

Check whether you already have it:

- **Mac:** open **Terminal** (Cmd + Space, type "Terminal", Enter) and run `python3 --version`
- **Windows:** open **Command Prompt** (Start menu, type "cmd", Enter) and run `python --version`

If you see 3.10 or higher, skip ahead. Otherwise download the installer from **https://www.python.org/downloads/** and run it.

> **Windows:** on the installer's first screen, tick **"Add python.exe to PATH"** before clicking Install.

Close and reopen Terminal or Command Prompt afterwards.

## Step 2: Get the project

On the project's GitHub page, click the green **Code** button → **Download ZIP**. Unzip it and move the folder into your **Documents** folder. (If you use GitHub Desktop, **Clone** works too.)

> **Important:** pick the folder's final location now. If you move or rename it after Step 3, the virtual environment breaks (see Troubleshooting).

Then go into the folder:

| Mac | Windows |
|---|---|
| `cd ~/Documents/job-hunt-agent` | `cd %USERPROFILE%\Documents\job-hunt-agent` |

If the folder name has `-main` on the end (ZIP downloads do this), use that name instead.

## Step 3: Create a virtual environment and install the add-ons

A virtual environment ("venv") is a private box of Python add-ons for this project only.

| | Mac | Windows |
|---|---|---|
| Create it | `python3 -m venv venv` | `python -m venv venv` |
| Switch it on | `source venv/bin/activate` | `venv\Scripts\activate` |
| Install add-ons | `pip install -r requirements.txt` | `pip install -r requirements.txt` |

You'll see **`(venv)`** at the start of the line when it's on.

> **Windows PowerShell** may say running scripts is disabled. Either use Command Prompt instead, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and answer `Y`.

**Every time you open a new terminal** to use the agent, go into the folder and switch the venv on again.

## Step 4: Create your private settings and resume files

The project ships with blank templates. Make your own copies (these stay on your computer and are never uploaded):

| Mac | Windows |
|---|---|
| `cp config.example.env config.env` | `copy config.example.env config.env` |
| `cp resume.example.txt resume.txt` | `copy resume.example.txt resume.txt` |

To edit them, a free code editor like **VS Code** (https://code.visualstudio.com) is easiest. If you use TextEdit on a Mac, choose Format → Make Plain Text first. On Windows, Notepad is fine.

## Step 5: Choose the AI

### Option A: Claude API (best results)

1. Create an account at **https://platform.claude.com** and add credits on the Billing page (minimum US $5, no free tier). With the default model, a run of 25 jobs costs about 1-2 US cents.
2. Create an API key (guide: https://platform.claude.com/docs/en/get-api-key) and copy it straight away.
3. In `config.env`, paste it after `ANTHROPIC_API_KEY=` and save.

Treat the key like a password: never post it or share a screenshot of `config.env`.

### Option B: Ollama (free, runs on your computer)

1. Install Ollama from **https://ollama.com/download** and open the app.
2. Download a small model: `ollama pull llama3.2:3b` (about 2 GB).
3. In `config.env`, change `AI_PROVIDER=claude` to `AI_PROVIDER=ollama` and save.

It's slower and its scores are rougher, but it costs nothing. Keep the Ollama app running while you use the agent.

## Step 6: Add your resume

Open `resume.txt`:

1. Edit the **WHAT I'M LOOKING FOR** lines: roles, experience level, cities, salary, deal-breakers. The AI uses these when scoring.
2. Delete the `PASTE YOUR RESUME HERE` line and the note under it, then paste your full resume text (select all in your resume PDF, copy, paste).
3. Save.

## Step 7: Practice run

```
python job_agent.py --demo
```

This scores 6 made-up jobs, so no job-site keys are needed. A report opens in your browser at the end.

## Step 8 (optional): Adzuna keys for jobs in Indian cities

Without Adzuna the agent only finds remote jobs. For city jobs, register for free at **https://developer.adzuna.com**. If the form asks for an organisation, your own name and your LinkedIn or GitHub link are fine. Paste the **Application ID** and **Application Key** into `config.env` after `ADZUNA_APP_ID=` and `ADZUNA_APP_KEY=`.

## Step 9: Real search

In `config.env`, set `JOB_KEYWORDS=` (for example `data analyst`) and, optionally, `JOB_LOCATION=` (for example `Bangalore`). Then:

```
python job_agent.py
```

Results go into a new folder inside `results/`:
- `report.html`: open it in your browser; click a title to see the posting
- `jobs.csv`: open with Excel or Numbers to sort and filter
- `cover_letters/`: one draft per top job; fix anything marked `[FILL IN: ...]`

Run it about once a day. It only shows jobs it hasn't shown you before.

---

## Useful options

```
python job_agent.py --keywords "react developer"   search for something else this run
python job_agent.py --max-jobs 10                 score fewer jobs (faster)
python job_agent.py --no-open                     don't open the browser at the end
python job_agent.py --help                        all options
```

To make the agent forget what it has shown you, delete `data/seen_jobs.json`.

**Mac shortcut:** run this once, then open a new Terminal window and type `jobhunt` to run everything:

```
echo "alias jobhunt='cd ~/Documents/job-hunt-agent && source venv/bin/activate && python job_agent.py'" >> ~/.zshrc
```

(Change the path if your folder is somewhere else.)

---

## Troubleshooting

| What you see | What to do |
|---|---|
| `command not found: python3` / `'python' is not recognized` | Install Python (Step 1). On Windows, reinstall and tick "Add python.exe to PATH". |
| `command not found: python` on Mac with `(venv)` showing | The folder was moved after the venv was created. Run `deactivate`, delete the `venv` folder, then redo Step 3. |
| `Missing packages` / `No module named ...` | Switch the venv on (Step 3), then try again. |
| `No such file or directory` | You're in the wrong folder. `cd` into the project folder first. |
| `No Claude API key found` / `Claude rejected your API key` | Check the key in `config.env` (no spaces), and that you saved the file. |
| `out of credits` | Add credits on the Billing page at platform.claude.com. |
| `Can't reach Ollama` | Open the Ollama app, then run again. |
| `Adzuna: skipped (...)` | Expected if you have no Adzuna keys. Otherwise re-copy both keys. |
| `Remotive: skipped (...)` | Their site was busy or limited you. Remotive asks for only a few requests a day. |
| `No new jobs right now` | Normal on some days. Try broader keywords, an empty `JOB_LOCATION`, or a larger `MAX_DAYS_OLD`. |
| Mac: double-clicking `config.env` says no application is set | Right-click it → Open With → TextEdit (or VS Code), or run `open -e config.env`. |
| SSL / certificate errors on Mac | In Finder go to Applications → Python 3.x and double-click `Install Certificates.command`. |
