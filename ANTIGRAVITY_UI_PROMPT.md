# Streamlit project maintenance prompt

```text
Continue the existing Project 16 Employee Leave Advisory Agent. Keep the application implemented in Streamlit only, using app.py and the existing leave_advisor.py functions. Do not add a separate HTML/JavaScript frontend or a custom HTTP server. Keep the People Desk forest-green and off-white visual style, responsive page layout, and seven working Streamlit sidebar pages: Overview, New request, My balances, My requests, My leave calendar, Policy guide, and Contact HR.

Treat data/leave_balances.csv, data/holidays.csv, and data/leave_requests.csv as the only source of employee, balance, holiday, and request records. Do not fabricate or seed records, sample values, entitlements, leave categories, holiday rows, or defaults. Do not modify these datasets except for a request created through the normal explicit confirmation flow. Preserve request validation, unique IDs, duplicate prevention, Pending Approval status, and no balance deduction at submission.

The fictional policy marked NOT APPROVED is not a decision source. Keep eligibility undetermined and clearly disclose when policy/workweek information is missing or illustrative. Do not invent alternatives, notice periods, documents, or approvers. Do not request medical details. Keep the synthetic-demo and responsible-AI notices. Update documentation and tests when changing behavior.
```
