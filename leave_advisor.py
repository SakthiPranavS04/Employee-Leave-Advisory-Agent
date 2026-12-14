"""Deterministic CSV-backed leave advisory logic for the synthetic demo."""

from __future__ import annotations

import csv
import json
import math
import os
import tempfile
import threading
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
BALANCE_FILE = DATA_DIR / "leave_balances.csv"
HOLIDAY_FILE = DATA_DIR / "holidays.csv"
REQUEST_FILE = DATA_DIR / "leave_requests.csv"
WEEKEND_DAYS = {5, 6}  # Supplied synthetic guide's clearly labelled demo assumption.
REQUEST_FIELDS = ["request_id", "employee_id", "leave_type", "start", "end", "days", "status"]
BALANCE_FIELDS = ["employee_id", "name", "location", "leave_type", "balance_days"]
HOLIDAY_FIELDS = ["location", "date", "name"]
_write_lock = threading.Lock()


class AdvisoryError(ValueError):
    """An input or source-data problem suitable for showing to the user."""


@dataclass(frozen=True)
class DemoConfig:
    weekend_days: frozenset[int] = frozenset(WEEKEND_DAYS)
    label: str = "Synthetic demonstration assumption"

    @property
    def description(self) -> str:
        names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        working = [names[i] for i in range(7) if i not in self.weekend_days]
        excluded = [names[i] for i in sorted(self.weekend_days)]
        return (f"Demo calendar treats {', '.join(working)} as working days and "
                f"{', '.join(excluded)} as weekends. This is not a confirmed company workweek.")


def _read_csv(path: Path, required_fields: list[str], *, allow_empty: bool = False) -> list[dict[str, str]]:
    if not path.is_file():
        raise AdvisoryError(f"Required data file is missing: {path.name}.")
    if allow_empty and path.stat().st_size == 0:
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames or []
            missing = [name for name in required_fields if name not in fields]
            if missing:
                raise AdvisoryError(f"{path.name} is missing required columns: {', '.join(missing)}.")
            return list(reader)
    except UnicodeDecodeError as exc:
        raise AdvisoryError(f"{path.name} is not valid UTF-8 CSV.") from exc


def _parse_date(value: str, label: str) -> date:
    if not isinstance(value, str) or not value.strip():
        raise AdvisoryError(f"{label} is required.")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise AdvisoryError(f"{label} must be a valid date in YYYY-MM-DD format.") from exc


def _need(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AdvisoryError(f"{label} is required.")
    return value.strip()


def lookup_employee(employee_id: str, *, balance_file: Path = BALANCE_FILE) -> dict[str, Any]:
    """Look up employee identity and location from the supplied balance rows."""
    employee_id = _need(employee_id, "Employee ID")
    rows = _read_csv(balance_file, BALANCE_FIELDS)
    matches = [r for r in rows if r["employee_id"].strip().casefold() == employee_id.casefold()]
    if not matches:
        return {"ok": False, "code": "employee_not_found", "message": f"No employee was found for ID {employee_id}.",
                "employee_id": employee_id, "source": balance_file.name, "synthetic_data": True}
    identities = {(r["name"].strip(), r["location"].strip()) for r in matches}
    if len(identities) != 1:
        return {"ok": False, "code": "ambiguous_employee", "message": "The employee ID maps to conflicting names or locations in the source data.",
                "employee_id": employee_id, "source": balance_file.name, "synthetic_data": True}
    name, location = next(iter(identities))
    if not location:
        return {"ok": False, "code": "location_missing", "message": f"Employee {employee_id} has no location in the supplied records, so a location calendar cannot be selected.",
                "employee_id": employee_id, "source": balance_file.name, "synthetic_data": True}
    return {"ok": True, "employee_id": employee_id, "name": name, "location": location,
            "source": balance_file.name, "synthetic_data": True}


def get_leave_balance(employee_id: str, leave_type: str, *, balance_file: Path = BALANCE_FILE) -> dict[str, Any]:
    """Return the matching synthetic balance without inferring an entitlement."""
    employee_id = _need(employee_id, "Employee ID")
    leave_type = _need(leave_type, "Leave type")
    rows = _read_csv(balance_file, BALANCE_FIELDS)
    by_employee = [r for r in rows if r["employee_id"].strip().casefold() == employee_id.casefold()]
    if not by_employee:
        return {"ok": False, "code": "employee_not_found", "message": f"No employee was found for ID {employee_id}.",
                "employee_id": employee_id, "leave_type": leave_type, "source": balance_file.name, "synthetic_data": True}
    matches = [r for r in by_employee if r["leave_type"].strip().casefold() == leave_type.casefold()]
    if not matches:
        return {"ok": False, "code": "balance_not_found", "message": f"No {leave_type} balance was found for employee {employee_id}.",
                "employee_id": employee_id, "leave_type": leave_type, "source": balance_file.name, "synthetic_data": True}
    if len(matches) != 1:
        return {"ok": False, "code": "ambiguous_balance", "message": "More than one matching balance row exists; no value was selected.",
                "employee_id": employee_id, "leave_type": leave_type, "source": balance_file.name, "synthetic_data": True}
    row = matches[0]
    try:
        balance = float(row["balance_days"])
        if not math.isfinite(balance) or balance < 0:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise AdvisoryError("The matching balance value is invalid; contact the data owner.") from exc
    if balance.is_integer():
        balance = int(balance)
    return {"ok": True, "employee_id": row["employee_id"].strip(), "name": row["name"].strip(),
            "location": row["location"].strip(), "leave_type": row["leave_type"].strip(),
            "balance_days": balance, "source": balance_file.name, "synthetic_data": True}


def get_holidays(location: str, *, holiday_file: Path = HOLIDAY_FILE) -> dict[str, Any]:
    """Return holidays for one exact location; never substitute another calendar."""
    location = _need(location, "Location")
    rows = _read_csv(holiday_file, HOLIDAY_FIELDS)
    matches = [r for r in rows if r["location"].strip().casefold() == location.casefold()]
    if not matches:
        return {"ok": False, "code": "holiday_calendar_not_found",
                "message": f"No holiday calendar was found for location {location}; working days cannot be calculated.",
                "location": location, "source": holiday_file.name, "synthetic_data": True, "holidays": []}
    holidays = []
    for row in matches:
        parsed = _parse_date(row["date"], "Holiday date")
        holidays.append({"date": parsed.isoformat(), "name": row["name"].strip()})
    return {"ok": True, "location": matches[0]["location"].strip(), "holidays": sorted(holidays, key=lambda x: x["date"]),
            "source": holiday_file.name, "synthetic_data": True}


def calculate_leave_days(start_date: str, end_date: str, holidays: Iterable[dict[str, str]] | Iterable[str],
                         *, config: DemoConfig = DemoConfig()) -> dict[str, Any]:
    """Count weekdays inclusively, excluding weekend days and listed holidays."""
    start = _parse_date(start_date, "Start date")
    end = _parse_date(end_date, "End date")
    if end < start:
        raise AdvisoryError("End date cannot be earlier than start date.")
    holiday_dates: set[date] = set()
    holiday_names: dict[date, str] = {}
    for item in holidays:
        if isinstance(item, str):
            raw_date, name = item, "Listed holiday"
        else:
            raw_date, name = item.get("date", ""), item.get("name", "Listed holiday")
        parsed = _parse_date(raw_date, "Holiday date")
        holiday_dates.add(parsed)
        holiday_names[parsed] = name
    days: list[date] = []
    current = start
    while current <= end:
        if current.weekday() not in config.weekend_days and current not in holiday_dates:
            days.append(current)
        current += timedelta(days=1)
    excluded_holidays = [{"date": d.isoformat(), "name": holiday_names[d]}
                         for d in sorted(holiday_dates) if start <= d <= end and d.weekday() not in config.weekend_days]
    return {"ok": True, "requested_working_days": len(days), "working_dates": [d.isoformat() for d in days],
            "excluded_holidays": excluded_holidays, "calendar_assumption": config.description,
            "calendar_status": config.label, "rules_applied": ["Date range is inclusive", config.description,
                "Applicable listed location holidays are excluded"],
            "source": "holidays.csv (synthetic demonstration data)"}


def check_leave_eligibility(employee_id: str, leave_type: str, start_date: str, end_date: str, *,
                            balance_file: Path = BALANCE_FILE, holiday_file: Path = HOLIDAY_FILE,
                            config: DemoConfig = DemoConfig()) -> dict[str, Any]:
    """Compare date demand to balance while leaving policy eligibility undetermined."""
    balance = get_leave_balance(employee_id, leave_type, balance_file=balance_file)
    if not balance["ok"]:
        return {"ok": False, "advice": "Cannot complete the balance check.", "error": balance,
                "policy_eligibility": "undetermined", "missing_information": [balance["message"]],
                "human_review_required": True, "sources": [balance_file.name], "synthetic_data": True}
    calendar = get_holidays(balance["location"], holiday_file=holiday_file)
    if not calendar["ok"]:
        return {"ok": False, "advice": "Cannot calculate requested working days.", "employee": balance,
                "error": calendar, "policy_eligibility": "undetermined", "missing_information": [calendar["message"]],
                "human_review_required": True, "sources": [balance_file.name, holiday_file.name], "synthetic_data": True}
    calculation = calculate_leave_days(start_date, end_date, calendar["holidays"], config=config)
    if calculation["requested_working_days"] == 0:
        excluded = calculation["excluded_holidays"]
        holiday_note = (" Listed location holidays excluded: " + ", ".join(
            f"{item['name']} ({item['date']})" for item in excluded) + ".") if excluded else ""
        raise AdvisoryError("The selected range contains no working days under the disclosed demo calendar." +
                            holiday_note + " Choose dates that include at least one demo working day.")
    shortage = max(0, calculation["requested_working_days"] - balance["balance_days"])
    balance_check = "insufficient" if shortage > 0 else "within_balance"
    return {"ok": True, "advice": ("The requested days exceed the listed balance." if shortage else
                                     "The requested days are within the listed balance."),
            "employee": {"employee_id": balance["employee_id"], "name": balance["name"], "location": balance["location"]},
            "leave_type": balance["leave_type"], "requested_working_days": calculation["requested_working_days"],
            "available_balance_days": balance["balance_days"], "shortfall_days": shortage,
            "projected_balance_after_approval": balance["balance_days"] - calculation["requested_working_days"],
            "balance_check": balance_check, "policy_eligibility": "undetermined",
            "policy_eligibility_message": "No approved leave policy was supplied; this balance comparison is not a full eligibility decision.",
            "calculation": calculation, "rules_applied": calculation["rules_applied"] +
                ["Compared requested working days with the matching synthetic balance only"],
            "evidence": [{"source": balance_file.name, "fields": ["employee_id", "name", "location", "leave_type", "balance_days"]},
                         {"source": holiday_file.name, "fields": ["location", "date", "name"]}],
            "missing_information": ["Approved policy eligibility rules and supported leave categories are not available."],
            "limitations": ["All included employee, balance, request, and holiday records are synthetic demonstration data.",
                            "The workweek is an illustrative demo setting, not an approved organizational rule.",
                            "No alternatives, notice periods, documents, or approver are inferred."],
            "human_review_required": True, "synthetic_data": True}


def _request_fingerprint(row: dict[str, str]) -> tuple[str, str, str, str]:
    return (row["employee_id"].strip().casefold(), row["leave_type"].strip().casefold(),
            row["start"].strip(), row["end"].strip())


def save_leave_request(employee_id: str, leave_type: str, start_date: str, end_date: str, *,
                       confirmation: bool, request_file: Path = REQUEST_FILE,
                       balance_file: Path = BALANCE_FILE, holiday_file: Path = HOLIDAY_FILE,
                       config: DemoConfig = DemoConfig()) -> dict[str, Any]:
    """Save one confirmed request as Pending Approval. Balance is never changed."""
    if confirmation is not True:
        return {"ok": False, "saved": False, "code": "confirmation_required",
                "message": "Nothing was saved. Explicit employee confirmation is required."}
    # Return an existing duplicate even when the old supplied row itself is not
    # valid under today's date-count validation (for example a weekend-only row).
    canonical_start = _parse_date(start_date, "Start date").isoformat()
    canonical_end = _parse_date(end_date, "End date").isoformat()
    employee_key = _need(employee_id, "Employee ID").casefold()
    type_key = _need(leave_type, "Leave type").casefold()
    with _write_lock:
        prior_rows = _read_csv(request_file, REQUEST_FIELDS, allow_empty=True)
        if any(_request_fingerprint(row) == (employee_key, type_key, canonical_start, canonical_end)
               for row in prior_rows):
            return {"ok": False, "saved": False, "code": "duplicate_request",
                    "message": "A request with the same employee, leave type, and dates already exists. No second request was created.",
                    "duplicate_prevented": True, "balance_deducted": False}
    preview = check_leave_eligibility(employee_id, leave_type, start_date, end_date,
                                      balance_file=balance_file, holiday_file=holiday_file, config=config)
    if not preview["ok"]:
        return {"ok": False, "saved": False, "code": "advice_incomplete",
                "message": "The request was not saved because the employee or location calendar could not be verified.", "result": preview}
    fields = _read_csv(request_file, REQUEST_FIELDS, allow_empty=True)
    proposed = {"request_id": "", "employee_id": preview["employee"]["employee_id"],
                "leave_type": preview["leave_type"], "start": _parse_date(start_date, "Start date").isoformat(),
                "end": _parse_date(end_date, "End date").isoformat(),
                "days": str(preview["requested_working_days"]), "status": "Pending Approval"}
    with _write_lock:
        # Re-read under lock to prevent two requests racing through the duplicate check.
        fields = _read_csv(request_file, REQUEST_FIELDS, allow_empty=True)
        fingerprint = _request_fingerprint(proposed)
        if any(_request_fingerprint(row) == fingerprint for row in fields):
            return {"ok": False, "saved": False, "code": "duplicate_request",
                    "message": "A request with the same employee, leave type, and dates already exists. No second request was created.",
                    "duplicate_prevented": True, "balance_deducted": False}
        existing_ids = {row["request_id"].strip() for row in fields}
        while True:
            request_id = f"LR-{uuid.uuid4().hex[:12].upper()}"
            if request_id not in existing_ids:
                break
        proposed["request_id"] = request_id
        request_file.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{request_file.name}.", suffix=".tmp", dir=request_file.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=REQUEST_FIELDS, lineterminator="\n")
                writer.writeheader()
                writer.writerows(fields)
                writer.writerow(proposed)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp_name, request_file)
        except Exception:
            try:
                os.unlink(tmp_name)
            except FileNotFoundError:
                pass
            raise
    return {"ok": True, "saved": True, "request_id": request_id, "status": "Pending Approval",
            "request": {k: proposed[k] for k in REQUEST_FIELDS}, "balance_deducted": False,
            "policy_eligibility": "undetermined", "message": "Your request was recorded as Pending Approval. This is not an approval."}


def get_employee_balances(employee_id: str, *, balance_file: Path = BALANCE_FILE) -> dict[str, Any]:
    """Return all supplied balance rows for one known demo employee."""
    employee = lookup_employee(employee_id, balance_file=balance_file)
    if not employee["ok"]:
        return {"ok": False, "error": employee, "synthetic_data": True}
    rows = _read_csv(balance_file, BALANCE_FIELDS)
    matches = [r for r in rows if r["employee_id"].strip().casefold() == employee["employee_id"].casefold()]
    seen: set[str] = set()
    balances = []
    for row in matches:
        kind = row["leave_type"].strip()
        key = kind.casefold()
        if key in seen:
            return {"ok": False, "code": "ambiguous_balance", "message": f"More than one balance row exists for {kind}.",
                    "employee": employee, "synthetic_data": True}
        seen.add(key)
        try:
            amount = float(row["balance_days"])
            if not math.isfinite(amount) or amount < 0:
                raise ValueError
        except (TypeError, ValueError) as exc:
            raise AdvisoryError(f"The {kind} balance value is invalid; contact the data owner.") from exc
        balances.append({"leave_type": kind, "balance_days": int(amount) if amount.is_integer() else amount})
    return {"ok": True, "employee": {k: employee[k] for k in ("employee_id", "name", "location")},
            "balances": sorted(balances, key=lambda x: x["leave_type"].casefold()),
            "source": balance_file.name, "synthetic_data": True}


def get_employee_requests(employee_id: str, *, balance_file: Path = BALANCE_FILE,
                          request_file: Path = REQUEST_FILE) -> dict[str, Any]:
    """Return request history for one known demo employee."""
    employee = lookup_employee(employee_id, balance_file=balance_file)
    if not employee["ok"]:
        return {"ok": False, "error": employee, "synthetic_data": True}
    rows = _read_csv(request_file, REQUEST_FIELDS, allow_empty=True)
    matches = []
    for row in rows:
        if row["employee_id"].strip().casefold() != employee["employee_id"].casefold():
            continue
        start = _parse_date(row["start"], "Request start date")
        end = _parse_date(row["end"], "Request end date")
        if end < start:
            raise AdvisoryError("A saved request has an end date earlier than its start date; contact the data owner.")
        matches.append({"request_id": row["request_id"].strip(), "leave_type": row["leave_type"].strip(),
                        "start": start.isoformat(), "end": end.isoformat(), "days": row["days"].strip(),
                        "status": row["status"].strip()})
    matches.sort(key=lambda r: (r["start"], r["request_id"]), reverse=True)
    return {"ok": True, "employee": {k: employee[k] for k in ("employee_id", "name", "location")},
            "requests": matches, "count": len(matches), "source": request_file.name, "synthetic_data": True}


def get_team_calendar(month: str, *, request_file: Path = REQUEST_FILE) -> dict[str, Any]:
    """List synthetic request records overlapping a YYYY-MM month; no approval decisions are made."""
    if not isinstance(month, str) or len(month) != 7:
        raise AdvisoryError("Month must be in YYYY-MM format.")
    try:
        first = datetime.strptime(month, "%Y-%m").date().replace(day=1)
    except ValueError as exc:
        raise AdvisoryError("Month must be a valid month in YYYY-MM format.") from exc
    if first.strftime("%Y-%m") != month:
        raise AdvisoryError("Month must be in YYYY-MM format.")
    next_month = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    last = next_month - timedelta(days=1)
    rows = _read_csv(request_file, REQUEST_FIELDS, allow_empty=True)
    events = []
    for row in rows:
        start = _parse_date(row["start"], "Request start date")
        end = _parse_date(row["end"], "Request end date")
        if end < start:
            raise AdvisoryError("A saved request has an end date earlier than its start date; contact the data owner.")
        if start <= last and end >= first:
            events.append({"employee_id": row["employee_id"].strip(), "leave_type": row["leave_type"].strip(),
                           "start": start.isoformat(), "end": end.isoformat(), "days": row["days"].strip(),
                           "status": row["status"].strip()})
    events.sort(key=lambda r: (r["start"], r["employee_id"].casefold()))
    return {"ok": True, "month": month, "events": events, "count": len(events),
            "source": request_file.name, "synthetic_data": True,
            "notice": "Calendar entries are synthetic demonstration requests, not real team schedules."}


def get_employee_calendar(employee_id: str, month: str, *, balance_file: Path = BALANCE_FILE,
                          request_file: Path = REQUEST_FILE, holiday_file: Path = HOLIDAY_FILE,
                          config: DemoConfig = DemoConfig()) -> dict[str, Any]:
    """Return only one matched employee's requests and location holidays for a month."""
    employee = lookup_employee(employee_id, balance_file=balance_file)
    if not employee["ok"]:
        return {"ok": False, "error": employee, "synthetic_data": True}
    if not employee["location"]:
        return {"ok": False, "code": "location_missing", "message": "No location is recorded for this employee; the personal calendar cannot be loaded."}
    month_data = get_team_calendar(month, request_file=request_file)
    all_requests = _read_csv(request_file, REQUEST_FIELDS, allow_empty=True)
    events = []
    first = datetime.strptime(month, "%Y-%m").date().replace(day=1)
    next_month = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    last = next_month - timedelta(days=1)
    for row in all_requests:
        if row["employee_id"].strip().casefold() != employee["employee_id"].casefold():
            continue
        start = _parse_date(row["start"], "Request start date")
        end = _parse_date(row["end"], "Request end date")
        if start <= last and end >= first:
            events.append({"request_id": row["request_id"].strip(), "leave_type": row["leave_type"].strip(),
                           "start": start.isoformat(), "end": end.isoformat(), "status": row["status"].strip()})
    holidays = get_holidays(employee["location"], holiday_file=holiday_file)
    if not holidays["ok"]:
        return {"ok": False, "code": holidays["code"], "message": holidays["message"], "employee": employee}
    events.sort(key=lambda r: (r["start"], r["leave_type"].casefold()))
    selected_holidays = [h for h in holidays["holidays"] if first <= date.fromisoformat(h["date"]) <= last]
    return {"ok": True, "employee": {k: employee[k] for k in ("employee_id", "name", "location")},
            "month": month_data["month"], "requests": events, "holidays": selected_holidays,
            "weekend_days": sorted(config.weekend_days), "calendar_assumption": config.description,
            "request_count": len(events), "synthetic_data": True,
            "source": [request_file.name, holiday_file.name]}


def get_policy_status() -> dict[str, Any]:
    """Describe policy-source availability without interpreting unapproved material."""
    return {"ok": True, "approved_policy_available": False, "status": "not_configured",
            "message": "No approved leave policy is connected. The fictional policy marked NOT APPROVED is not used as a decision source.",
            "topics_to_confirm": ["Supported leave types", "Eligibility and entitlements", "Notice periods",
                                  "Required documents", "Official workweek by location", "Official holiday calendars",
                                  "Approval authority and process", "HR owner and escalation contact",
                                  "Balance update timing", "Retention and access controls"],
            "synthetic_data": True}


def get_hr_contact_status() -> dict[str, Any]:
    """Return only whether an HR contact was supplied; never invent contact details."""
    return {"ok": True, "configured": False,
            "message": "No HR contact or escalation details were supplied. Ask the project owner to configure an approved contact.",
            "synthetic_data": True}


def get_overview(employee_id: str, *, balance_file: Path = BALANCE_FILE,
                 request_file: Path = REQUEST_FILE) -> dict[str, Any]:
    balances = get_employee_balances(employee_id, balance_file=balance_file)
    if not balances["ok"]:
        return balances
    requests = get_employee_requests(employee_id, balance_file=balance_file, request_file=request_file)
    if not requests["ok"]:
        return requests
    pending = sum(1 for row in requests["requests"] if row["status"].casefold() == "pending approval")
    return {"ok": True, "employee": balances["employee"], "balance_count": len(balances["balances"]),
            "balances": balances["balances"], "request_count": requests["count"],
            "pending_request_count": pending, "recent_requests": requests["requests"][:5],
            "synthetic_data": True}


def list_supported_demo_options(*, balance_file: Path = BALANCE_FILE) -> dict[str, Any]:
    rows = _read_csv(balance_file, BALANCE_FIELDS)
    return {"leave_types": sorted({r["leave_type"].strip() for r in rows if r["leave_type"].strip()}),
            "synthetic_data": True, "banner": "SYNTHETIC DEMONSTRATION DATA — NOT REAL"}


__all__ = ["AdvisoryError", "DemoConfig", "lookup_employee", "get_leave_balance", "get_holidays",
           "calculate_leave_days", "check_leave_eligibility", "save_leave_request", "get_employee_balances",
           "get_employee_requests", "get_team_calendar", "get_policy_status", "get_hr_contact_status",
           "get_overview", "list_supported_demo_options", "get_employee_calendar"]
