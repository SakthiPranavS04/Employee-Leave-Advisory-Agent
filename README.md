# Project 16 — Employee Leave Advisory Agent

This local app uses **Streamlit** for its interface and `leave_advisor.py` for deterministic CSV-backed logic. It reads only the supplied synthetic datasets. The fictional policy marked **NOT APPROVED** is not used as a decision source. Eligibility remains undetermined.

## Run in VS Code

Use Python 3.10 or newer in the selected VS Code interpreter:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Alternatively choose **Run Project 16 Streamlit app** from VS Code Tasks or start the **Project 16: Streamlit leave advisor** debug configuration. Streamlit prints the local browser URL when it starts.

## Project files

- `app.py` — Streamlit multipage app: Overview, New request, My balances, My requests, My leave calendar, Policy guide, and Contact HR.
- `leave_advisor.py` — employee and balance lookup, location holiday lookup, working-day count, balance comparison, personal calendar data, and duplicate-safe confirmed request writing.
- `requirements.txt` — Streamlit runtime dependency.
- `.streamlit/config.toml` — People Desk green theme.
- `data/leave_balances.csv`, `data/holidays.csv`, `data/leave_requests.csv` — existing supplied synthetic datasets; not replaced with generated data.
- `tests/test_leave_advisor.py` — backend tests using temporary copies of the CSV files.

## Safeguards and limits

- Employee records, leave types, balances, holidays, and saved request history are loaded from the supplied CSVs only. Missing matches are reported rather than filled with defaults.
- The configured Monday–Friday workweek is an illustrative demo assumption, not an approved company rule. Holidays are matched only to the employee's location.
- The approved policy source is unavailable. The app does not invent eligibility, entitlements, alternatives, notice periods, required documents, or approval authority.
- A shortfall is shown with a projected balance for explanation. Submission does not deduct the balance and is not an approval.
- A new request is written only after the employee checks the explicit confirmation and submits. IDs are unique; duplicate employee/type/date requests are rejected; status is `Pending Approval`.
- The app does not ask for medical details. Data is synthetic, and this local demo does not authenticate users or connect to HR systems.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Tests operate on temporary CSV copies; they do not modify the supplied data files.

## Before real use

Approved leave policy, official workweeks and holiday calendars, authorized employee records, approval/escalation contacts, identity/access controls, retention rules, and balance-update timing still need confirmed sources. `KnowledgeSource/` was not available in the supplied project files.
