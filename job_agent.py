"""Job Hunt AI Agent: start here.

    python job_agent.py                         real job search
    python job_agent.py --demo                  practice run with sample_jobs.json
    python job_agent.py --keywords "data analyst"
    python job_agent.py --help                  all options

The code lives in the jobhunt/ folder, one small file per step.
"""

import importlib.util
import sys

if sys.version_info < (3, 10):
    sys.exit("This project needs Python 3.10 or newer. Check with: python3 --version")

if not all(importlib.util.find_spec(name) for name in ("dotenv", "requests", "anthropic")):
    sys.exit("Missing packages. Make sure your virtual environment is active, then run:\n"
             "    pip install -r requirements.txt")

from jobhunt.cli import main

if __name__ == "__main__":
    main()
