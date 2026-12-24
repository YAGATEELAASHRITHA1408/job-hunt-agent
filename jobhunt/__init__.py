"""Job Hunt AI Agent: finds jobs, scores them against your resume, and drafts cover letters.

The work is split into one small module per step, so each part is easy to read and test:

    config.py   load your settings from config.env
    models.py   the Job record that every step passes along
    sources.py  Step 1 SEARCH: fetch listings from Adzuna and Remotive
    filters.py  Step 2 REMEMBER: keyword filter, duplicate removal, seen-jobs memory
    brain.py    the AI connection (Claude API or a local Ollama model)
    scoring.py  Step 3 SCORE and Step 4 WRITE: the prompts and how replies are read
    report.py   Step 5 REPORT: CSV spreadsheet, HTML page, cover letter files
    cli.py      runs the steps in order and handles command-line options
"""

__version__ = "1.1.0"
