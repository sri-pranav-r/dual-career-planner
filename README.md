# Dual-Career Planner

[![Tests](https://github.com/sri-pranav-r/dual-career-planner/actions/workflows/tests.yml/badge.svg)](https://github.com/sri-pranav-r/dual-career-planner/actions/workflows/tests.yml)

A planner for college athletes who have to balance sport and studies. It finds where tournaments clash with classes and exams, writes the leave letter and tracks its sign-off, projects attendance, and watches training load. Athletes, coaches, faculty and the sports office each get their own view.

![Athlete home page with the next tournament, clashes, attendance and training load](docs/images/athlete-home.png)

## Features
- **Clash detection:** every class, lab and exam that falls inside a tournament, travel days included.
- **Exemption letters:** a ready-to-sign Word document and an email version, with sign-off by the Physical Education Director (PED), proctor, Head of Department (HoD) and Dean. Faculty can check a letter by scanning its QR code.
- **Attendance projection:** the expected percentage per subject after sport days, against limits the college sets.
- **Make-up tests:** requests for each missed test, scheduled by faculty.
- **Training load:** session load, acute:chronic workload ratio (ACWR), wellness, injuries and taper plans, without wearables.
- **Next 14 days:** one daily plan that combines tests, travel, training and recovery, and names the rule behind each suggestion.
- **Imports:** timetables from Excel, CSV or a photo, and exam calendars from PDF.
- **Reminders:** in the app, and optionally by SMS or WhatsApp.

| Clashes | Training load |
|---|---|
| ![Clash list for a tournament](docs/images/clashes.png) | ![Training load charts with a high-risk warning](docs/images/training-load.png) |

![Coach view of the letter sign-off board](docs/images/letter-sign-off.png)

All names and records in the screenshots are made up.

## Tech stack
Python 3.11+, [Streamlit](https://streamlit.io), SQLite and pandas. Letters use python-docx and qrcode; imports use openpyxl, pdfplumber and Tesseract OCR.

## Quick start
```bash
git clone https://github.com/sri-pranav-r/dual-career-planner.git
cd dual-career-planner
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501. A new planner starts empty, with no built-in accounts. It asks for a setup code, which it prints in the terminal, and then you create the first admin.

Reading timetables from photos also needs the [Tesseract](https://github.com/tesseract-ocr/tesseract) program. Everything else works without it.

### Try it with sample data
This fills a separate database with made-up athletes, tournaments and logins:

```bash
python -c "import testkit; testkit.seeded_db('demo.db')"
PLANNER_DB=demo.db streamlit run app.py
```

In PowerShell, replace the second line with `$env:PLANNER_DB="demo.db"; streamlit run app.py`.

Sign in as `1XX25CS012` (athlete), `coach.cricket`, `ped`, `proctor.cse`, `hod.cse` or `admin`. The password for all of them is `fixture-pass-2468`. Never use this database for a real deployment.

## Documentation
| Guide | What it covers |
|---|---|
| [User guide](docs/USER_GUIDE.md) | What each role sees, what each page does, and how the numbers are worked out |
| [Deployment](docs/DEPLOYMENT.md) | Streamlit Cloud or your own server, secrets, backups, reminders and security |
| [Architecture](docs/ARCHITECTURE.md) | Database tables, permissions, events, and how to add a feature |

## Project structure
```
app.py            Streamlit UI and routing by role
core.py           clash detection, training load and the letter document
data.py           database schema, queries, backup and restore
auth.py           sign-in, roles, permissions and sessions
nav.py            menus and page styling
settings.py       college rules and letter wording
firstrun.py       first-time setup
config.py  hooks.py  legal.py  letterdoc.py  roster.py
features/         self-contained modules, each with its own logic, UI, schema and tests
  imports/  letters/  plan/  records/  reminders/  squad/  verification/
tests/            tests for the core modules and a run through every page as every role
testkit.py        made-up records for tests and for trying the app
docs/             guides and screenshots
```

## Tests
```bash
pip install -r requirements-dev.txt
ruff check .
python -m pytest -q
```

The tests build their own temporary databases and never touch `planner.db`. GitHub Actions runs them on Python 3.11 and 3.13.

## Privacy
The planner stores personal and health data. Databases, backups and secrets are listed in `.gitignore`; keep them out of commits. Athletes must accept a data notice before they use the app, and can download their data or ask for it to be deleted.

## License
MIT. See [LICENSE](LICENSE).
