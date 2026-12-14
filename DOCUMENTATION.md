# Project 16 — Streamlit Application Documentation

## Runtime and entry point

The application is a Streamlit multipage app. It has no standalone HTTP-server or browser-JavaScript frontend. Install dependencies and run it with:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app uses native Streamlit page navigation in the sidebar. Its seven pages are Overview, New request, My balances, My requests, My leave calendar, Policy guide, and Contact HR. The employee lookup form appears in the shared sidebar, so the selected dataset profile is available across pages during the Streamlit session.

## Existing data sources

`leave_advisor.py` reads the existing files under `data/`:

- `leave_balances.csv`: employee ID, name, location, leave type, and listed balance.
- `holidays.csv`: location-specific date and holiday name.
- `leave_requests.csv`: request ID, employee ID, leave type, start/end dates, requested workdays, and status.

Leave types are enumerated from the balance dataset. Employee identity and location are matched from the same source because no separate employee dataset was supplied. Missing employees, balances, or location calendars return an error; no values are fabricated to fill gaps.

## Request handling

The app calls `check_leave_eligibility` for a date preview. The backend counts the inclusive date range, excludes the disclosed Saturday/Sunday demo weekend and listed weekday holidays for the matched employee's location, then compares that day count to the matching balance row. A range with zero working days is rejected. A projected post-approval balance and any shortfall are explanatory estimates only.

No approved leave policy was supplied. The fictional policy marked NOT APPROVED is not interpreted. Policy eligibility stays `undetermined`, no alternatives or approval authority are inferred, and the app states that no approved policy citation is available.

The user must explicitly check a confirmation and submit the form. `save_leave_request` rechecks the data, prevents duplicates under a write lock, assigns a unique `LR-…` ID, and writes status `Pending Approval`. It does not modify a balance. No reason or medical detail is collected.

## Personal calendar

`get_employee_calendar(employee_id, month)` returns only that employee's overlapping request records and exact-location holidays from the existing CSVs. The month view displays status and leave-type text for each request, color as a secondary cue, a distinct holiday marker, shaded configured demo weekends, and an unsaved selected-date preview. A selection control reveals entry date, type, and status. Missing requests produce an empty state that explicitly does not mean availability or approval.

## Safeguards and limitations

All source records are synthetic demo data. The configured weekday pattern is illustrative and not an approved company calendar. Streamlit session state is for this local demonstration; there is no authentication, authorization, or HR-system integration. Do not connect real employee data without approved policy, trusted data, identity/access controls, and retention rules.

## Verification

Run the backend suite with `python -m unittest discover -s tests -v`. Request-writing tests use temporary copies of the datasets.
