"""Streamlit application for Project 16's synthetic leave advisory demo."""

from __future__ import annotations

import calendar
import html
from datetime import date
from typing import Any

import streamlit as st

from leave_advisor import (
    AdvisoryError,
    check_leave_eligibility,
    get_employee_balances,
    get_employee_calendar,
    get_employee_requests,
    get_hr_contact_status,
    get_overview,
    get_policy_status,
    list_supported_demo_options,
    lookup_employee,
    save_leave_request,
)


st.set_page_config(page_title="People Desk · Leave Advisor", page_icon="✳", layout="wide")

st.markdown(
    """
    <style>
      :root { --pd-green:#176b55; --pd-ink:#193a31; --pd-muted:#687b72; --pd-line:#dce7df; }
      .block-container {padding-top:1.5rem;padding-bottom:3rem;max-width:1440px}
      [data-testid="stSidebar"] {background:#173b34}
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h1,
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2,
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {color:#f3f7f3}
      [data-testid="stSidebar"] label {color:#f3f7f3!important}
      .brand {font-size:1.25rem;font-weight:750;color:#f5f8f4;letter-spacing:-.03em}
      .brand small {display:block;font-size:.65rem;letter-spacing:.14em;color:#bad0c4;font-weight:650}
      .hero {padding:1.4rem 1.6rem;border:1px solid #d8e7dc;border-radius:20px;background:linear-gradient(115deg,#eaf3eb,#f6f8f1 64%,#e5efdf);margin:.3rem 0 1.2rem}
      .eyebrow {font-size:.72rem;letter-spacing:.14em;text-transform:uppercase;color:#447461;font-weight:800}
      .hero-title {font-size:clamp(1.7rem,3vw,2.5rem);line-height:1.1;letter-spacing:-.045em;color:#18372f;font-weight:760;margin:.45rem 0}
      .hero-copy {color:#536b60;font-size:.96rem;max-width:760px}
      .demo-note {padding:.75rem 1rem;border:1px solid #efdcb1;background:#fff8e9;border-radius:12px;color:#74581c;margin:.5rem 0 1.1rem}
      .advisor-card {border:1px solid var(--pd-line);border-radius:16px;padding:1rem 1.1rem;background:#fff;margin:.5rem 0}
      .soft-card {border:1px solid var(--pd-line);border-radius:14px;padding:1rem;background:#f8fbf8;margin:.35rem 0}
      .calendar-scroll {width:100%;overflow-x:auto;border:1px solid #dce7df;border-radius:14px;background:white}
      .month-grid {display:grid;grid-template-columns:repeat(7,minmax(88px,1fr));min-width:650px}
      .weekday {padding:.7rem .45rem;background:#f4f8f4;color:#63776c;font-size:.72rem;font-weight:750;text-align:center;border-bottom:1px solid #e7eee8}
      .day {min-height:105px;padding:.45rem;border-right:1px solid #edf1ed;border-bottom:1px solid #edf1ed;background:#fff}
      .day.weekend {background:#f5f7f5}.day.outside {background:#fafbfa;color:#b5beb8}
      .day-number {font-size:.78rem;font-weight:750;color:#50665a;margin-bottom:.3rem}
      .entry {display:block;margin:.22rem 0;padding:.25rem .35rem;border-radius:5px;font-size:.65rem;line-height:1.25;overflow-wrap:anywhere;border-left:3px solid #89948d;background:#f0f2f0;color:#46564c}
      .entry.approved {border-color:#348355;background:#e8f4eb;color:#245d39}
      .entry.pending {border-color:#d3952c;background:#fff3d9;color:#765316}
      .entry.inactive {border-color:#9ba39e;background:#eff1ef;color:#56635a}
      .entry.holiday {border-color:#7957a6;background:#f2edfa;color:#5d4387}
      .entry.preview {border:1px dashed #176b55;background:#edf6ef;color:#215c46}
      .legend {display:flex;gap:.65rem 1.1rem;flex-wrap:wrap;margin:.6rem 0 1rem;color:#54695c;font-size:.8rem}
      .legend span {white-space:nowrap}
      @media(max-width:640px) {
        .block-container {padding:1rem .8rem 2rem}
        .hero {padding:1rem;border-radius:14px}
        .day {min-height:82px;padding:.3rem}
        .entry {font-size:.6rem}
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="demo-note"><b>Demonstration only.</b> Employee, balance, request, and holiday records are synthetic. This tool does not determine policy eligibility or make HR decisions.</div>', unsafe_allow_html=True)


def _employee() -> dict[str, Any] | None:
    return st.session_state.get("loaded_employee")


def _require_employee() -> dict[str, Any] | None:
    employee = _employee()
    if not employee:
        st.info("Load an employee ID from the supplied records in the sidebar to view personal information.")
        return None
    st.caption(f"Loaded demo profile · {employee['name']} · {employee['employee_id']} · {employee['location']}")
    return employee


def _hero(kicker: str, title: str, copy: str) -> None:
    st.markdown(
        f'<div class="hero"><div class="eyebrow">{html.escape(kicker)}</div>'
        f'<div class="hero-title">{html.escape(title)}</div><div class="hero-copy">{html.escape(copy)}</div></div>',
        unsafe_allow_html=True,
    )


def _employee_error(result: dict[str, Any]) -> str:
    nested = result.get("error")
    if isinstance(nested, dict):
        return str(nested.get("message", "No matching employee was found."))
    return str(result.get("message", "No matching record was found."))


def _single_date(value: Any) -> date | None:
    """Normalize Streamlit's empty/single-date widget return shapes."""
    if isinstance(value, (tuple, list)):
        return value[0] if len(value) == 1 and isinstance(value[0], date) else None
    return value if isinstance(value, date) else None


def overview_page() -> None:
    _hero("My workspace · Project 16", "Your leave overview", "A clear view of the supplied balance and request records for the employee loaded in this session.")
    employee = _require_employee()
    if not employee:
        return
    try:
        result = get_overview(employee["employee_id"])
        if not result.get("ok"):
            st.error(_employee_error(result))
            return
        cols = st.columns(3)
        cols[0].metric("Balance categories", result["balance_count"])
        cols[1].metric("Recorded requests", result["request_count"])
        cols[2].metric("Pending in supplied file", result["pending_request_count"])
        st.subheader(f"Welcome, {result['employee']['name']}")
        st.caption(f"{result['employee']['employee_id']} · {result['employee']['location']} · synthetic demo records")
        st.subheader("Recent requests")
        if result["recent_requests"]:
            st.dataframe(result["recent_requests"], hide_index=True, width="stretch")
        else:
            st.info("No requests were found for this employee in the supplied request dataset.")
    except AdvisoryError as exc:
        st.error(str(exc))


def request_page() -> None:
    _hero("Employee self-service · Leave planner", "Plan time away with clarity.", "Check dates against the loaded employee’s supplied balance and location holiday records. Review everything before saving.")
    employee = _require_employee()
    try:
        options = list_supported_demo_options()["leave_types"]
    except AdvisoryError as exc:
        options = []
        st.error(str(exc))
    has_advice = bool(st.session_state.get("leave_advice"))
    left, right = st.columns([1.12, .88], gap="large")
    with left:
        st.subheader("Plan a leave request")
        st.caption("Leave types are drawn from the supplied balance dataset; they are not confirmed policy categories.")
        with st.form("leave_advice_form", clear_on_submit=False):
            leave_type = st.selectbox("Leave type", options, index=None, placeholder="Select a dataset leave type", key="request_leave_type", disabled=has_advice)
            start_date = st.date_input("First day", value=None, key="request_start", format="DD-MM-YYYY", disabled=has_advice)
            end_date = st.date_input("Last day", value=None, key="request_end", format="DD-MM-YYYY", disabled=has_advice)
            check = st.form_submit_button("Check my dates", type="primary", width="stretch", disabled=not employee or has_advice)
        if has_advice and st.button("Edit request details", key="edit_request_details"):
            st.session_state.pop("leave_advice", None)
            st.session_state.pop("leave_submission", None)
            st.rerun()
        start_date = _single_date(start_date)
        end_date = _single_date(end_date)
        if not employee:
            st.caption("Load an employee from the sidebar to enable the request check.")
        if check:
            st.session_state["advice_nonce"] = st.session_state.get("advice_nonce", 0) + 1
            st.session_state.pop("leave_advice", None)
            st.session_state.pop("leave_submission", None)
            if not employee:
                st.error("Load a valid employee ID before checking dates.")
            elif not leave_type or not start_date or not end_date:
                st.error("Select a leave type, first day, and last day.")
            elif end_date < start_date:
                st.error("The last day cannot be earlier than the first day.")
            else:
                payload = {"employee_id": employee["employee_id"], "leave_type": leave_type,
                           "start": start_date.isoformat(), "end": end_date.isoformat()}
                st.session_state["calendar_preview"] = payload
                try:
                    result = check_leave_eligibility(**{
                        "employee_id": payload["employee_id"], "leave_type": payload["leave_type"],
                        "start_date": payload["start"], "end_date": payload["end"],
                    })
                    if result.get("ok"):
                        st.session_state["leave_advice"] = {"payload": payload, "result": result}
                    else:
                        st.error(_employee_error(result))
                except AdvisoryError as exc:
                    st.error(str(exc))

    advice = st.session_state.get("leave_advice")
    with right:
        st.subheader("Your advisor")
        st.markdown("**Policy eligibility · Undetermined**")
        st.write("No approved policy source or section is available. A balance comparison is not an eligibility decision or approval; human review is needed.")
        if advice:
            result = advice["result"]
            payload = advice["payload"]
            st.markdown(f"**Advice for {result['employee']['name']} · {result['employee']['location']}**")
            stats = st.columns(3)
            stats[0].metric("Working days", result["requested_working_days"])
            stats[1].metric("Dataset balance", result["available_balance_days"])
            stats[2].metric("Projected after approval", result["projected_balance_after_approval"])
            if result["shortfall_days"]:
                st.warning(f"The request is {result['shortfall_days']} day(s) above the listed balance. The projected balance would be {result['projected_balance_after_approval']} days. The supplied policy does not describe alternatives, so none are suggested.")
            else:
                st.info("Requested days are within the listed dataset balance. This does not establish eligibility or approval.")
            st.caption(result["calculation"]["calendar_assumption"])
            excluded = result["calculation"]["excluded_holidays"]
            st.markdown("**Listed location holidays excluded from the count**")
            if excluded:
                for holiday in excluded:
                    st.write(f"• {holiday['name']} · {holiday['date']}")
            else:
                st.write("No listed weekday holiday falls in this range.")
            sources = ", ".join(item["source"] for item in result["evidence"])
            st.caption(f"Data sources: {sources}. No approved policy citation is available.")
            st.markdown("**Request summary**")
            st.write(f"{payload['leave_type']} · {payload['start']} to {payload['end']} · {result['requested_working_days']} working day(s)")
            st.write("Submission records the request as Pending Approval. It does not deduct leave balance.")
            confirmation_key = f"confirm_request_{st.session_state.get('advice_nonce', 0)}"
            submitted = st.session_state.get("leave_submission")
            if submitted and submitted.get("ok"):
                st.success(f"Request saved · {submitted['request_id']} · {submitted['status']}. This is not an approval; balance was not deducted.")
            else:
                confirmed = st.checkbox("I confirm I want to record this request as Pending Approval. I understand this demo does not approve it.", key=confirmation_key)
                save = st.button("Confirm and submit request", type="primary", disabled=not confirmed, width="stretch")
                if save:
                    try:
                        submitted = save_leave_request(**{
                            "employee_id": payload["employee_id"], "leave_type": payload["leave_type"],
                            "start_date": payload["start"], "end_date": payload["end"], "confirmation": confirmed,
                        })
                        st.session_state["leave_submission"] = submitted
                        if submitted.get("saved"):
                            st.rerun()
                        if submitted.get("code") == "duplicate_request":
                            st.warning(submitted["message"])
                        else:
                            st.error(submitted.get("message", "The request could not be saved."))
                    except AdvisoryError as exc:
                        st.error(str(exc))
        else:
            st.info("Complete the date check to see a request-specific day count, balance comparison, holiday list, and confirmation summary here.")
        st.markdown("**What happens next**")
        st.write("1. Check working days using the disclosed demo workweek and the matched location holidays.\n2. Compare the result with the listed balance.\n3. You choose whether to confirm. A saved request remains Pending Approval.")


def balances_page() -> None:
    _hero("My time off", "My balances", "Balances shown here are the rows supplied for the employee you loaded.")
    employee = _require_employee()
    if not employee:
        return
    try:
        result = get_employee_balances(employee["employee_id"])
        if not result.get("ok"):
            st.error(_employee_error(result))
            return
        st.caption(f"From {result['source']} · synthetic sample values, not verified entitlements")
        cols = st.columns(3)
        for index, balance in enumerate(result["balances"]):
            with cols[index % len(cols)]:
                st.metric(balance["leave_type"], f"{balance['balance_days']} days")
    except AdvisoryError as exc:
        st.error(str(exc))


def requests_page() -> None:
    _hero("Request history", "My requests", "Review the requests recorded for your loaded employee in the supplied dataset.")
    employee = _require_employee()
    if not employee:
        return
    try:
        result = get_employee_requests(employee["employee_id"])
        if not result.get("ok"):
            st.error(_employee_error(result))
        elif result["requests"]:
            st.caption(f"{result['count']} row(s) from {result['source']}. Status is shown as stored; this app has no approval action.")
            st.dataframe(result["requests"], hide_index=True, width="stretch")
        else:
            st.info("No request rows were found for this employee. This does not imply availability or approval.")
    except AdvisoryError as exc:
        st.error(str(exc))


def calendar_page() -> None:
    _hero("My time off", "My leave calendar", "Personal leave requests and listed public holidays for the selected month.")
    employee = _require_employee()
    legend = (
        "<div class='legend'><span>🟢 Approved</span><span>🟠 Pending Approval</span>"
        "<span>⚪ Rejected / cancelled / other</span><span>✦ Public holiday</span>"
        "<span>◇ Unsaved preview</span><span>░ Weekend</span></div>"
    )
    st.markdown(legend, unsafe_allow_html=True)
    if "calendar_month" not in st.session_state:
        now = date.today()
        st.session_state["calendar_month"] = date(now.year, now.month, 1)
    month_cols = st.columns([1, 4, 1])
    today = date.today()
    with month_cols[0]:
        st.button("← Previous", key="calendar_previous", on_click=_shift_calendar_month, args=(-1,), width="stretch")
    with month_cols[1]:
        month_value = st.date_input("Choose a date in the month", key="calendar_month", format="YYYY-MM-DD")
    with month_cols[2]:
        st.button("Next →", key="calendar_next", on_click=_shift_calendar_month, args=(1,), width="stretch")
    month_start = date(month_value.year, month_value.month, 1)
    month_label = month_start.strftime("%B %Y")
    st.subheader(month_label)
    if not employee:
        return
    try:
        result = get_employee_calendar(employee["employee_id"], month_start.strftime("%Y-%m"))
        if not result.get("ok"):
            st.error(_employee_error(result))
            return
        request_rows = result["requests"]
        holidays_by_date = {item["date"]: item for item in result["holidays"]}
        preview = st.session_state.get("calendar_preview")
        if preview and preview.get("employee_id", "").casefold() != employee["employee_id"].casefold():
            preview = None
        config = calendar.Calendar(firstweekday=0)
        days = list(config.itermonthdates(month_start.year, month_start.month))
        headings = "".join(f"<div class='weekday'>{name}</div>" for name in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))
        cells: list[str] = []
        selectable: dict[str, tuple[str, str, str]] = {}
        for day in days:
            iso = day.isoformat()
            in_month = day.month == month_start.month
            weekend = day.weekday() in result["weekend_days"]
            cls = "day" + (" weekend" if weekend else "") + (" outside" if not in_month else "")
            entries: list[str] = []
            holiday = holidays_by_date.get(iso)
            if holiday:
                entries.append(f"<div class='entry holiday'>✦ {html.escape(holiday['name'])} · Public holiday</div>")
                selectable[f"{iso} · {holiday['name']} · Public holiday"] = (iso, holiday["name"], "Public holiday")
            for event in request_rows:
                if event["start"] <= iso <= event["end"]:
                    status = event["status"]
                    normalized = status.casefold()
                    status_class = "approved" if normalized == "approved" else "pending" if normalized == "pending approval" else "inactive"
                    entries.append(f"<div class='entry {status_class}'>{html.escape(event['leave_type'])} · {html.escape(status)}</div>")
                selectable[f"{iso} · {event['leave_type']} · {status} · {event['request_id']}"] = (iso, event["leave_type"], status)
            if in_month and preview and preview.get("start") <= iso <= preview.get("end"):
                entries.append(f"<div class='entry preview'>◇ {html.escape(preview['leave_type'])} · Unsaved preview</div>")
                selectable[f"{iso} · {preview['leave_type']} · Unsaved preview"] = (iso, preview["leave_type"], "Unsaved preview")
            cells.append(f"<div class='{cls}'><div class='day-number'>{day.day}</div>{''.join(entries)}</div>")
        st.markdown(f"<div class='calendar-scroll'><div class='month-grid'>{headings}{''.join(cells)}</div></div>", unsafe_allow_html=True)
        if selectable:
            choice = st.selectbox("Inspect a calendar entry", list(selectable), key="calendar_entry_detail")
            selected = selectable[choice]
            st.info(f"Date: {selected[0]} · Type: {selected[1]} · Status: {selected[2]}")
        if not request_rows:
            st.info("No requests are present in the supplied dataset for this employee and month. Empty dates do not imply availability or approval.")
        st.caption(f"Weekends follow the illustrative demo assumption. Holidays and requests are read from {', '.join(result['source'])}. All records are synthetic.")
    except AdvisoryError as exc:
        st.error(str(exc))


def policy_page() -> None:
    _hero("Advisory sources", "Policy guide", "The advisor reports what its supplied data can and cannot establish.")
    result = get_policy_status()
    st.warning(result["message"])
    st.markdown("**Policy eligibility stays undetermined.** The dataset balance comparison is not a decision about eligibility or approval. No policy source or section is available to cite.")
    st.subheader("Information requiring an approved source")
    cols = st.columns(2)
    for index, topic in enumerate(result["topics_to_confirm"]):
        cols[index % 2].markdown(f"- {topic}")


def contact_page() -> None:
    _hero("Support", "Contact HR", "Only contact details supplied by an approved project source can be shown here.")
    result = get_hr_contact_status()
    st.info(result["message"])
    st.caption("No email address, phone number, approver, or escalation contact has been configured.")


def _shift_calendar_month(amount: int) -> None:
    current = st.session_state.get("calendar_month", date.today())
    absolute = current.year * 12 + (current.month - 1) + amount
    year, month_zero = divmod(absolute, 12)
    st.session_state["calendar_month"] = date(year, month_zero + 1, 1)


pages = {
    "My workspace": [
        st.Page(request_page, title="New request", icon="📝", url_path="request"),
        st.Page(overview_page, title="Overview", icon="🏠", url_path="overview"),
        st.Page(balances_page, title="My balances", icon="💼", url_path="balances"),
        st.Page(requests_page, title="My requests", icon="🗂️", url_path="requests"),
        st.Page(calendar_page, title="My leave calendar", icon="📅", url_path="calendar"),
    ],
    "Support": [
        st.Page(policy_page, title="Policy guide", icon="📘", url_path="policy"),
        st.Page(contact_page, title="Contact HR", icon="💬", url_path="contact"),
    ],
}
page = st.navigation(pages, position="sidebar", expanded=True)

st.sidebar.markdown('<div class="brand">✳ People Desk<small>LEAVE ADVISOR · PROJECT 16</small></div>', unsafe_allow_html=True)
st.sidebar.caption("Synthetic demonstration environment")
with st.sidebar.form("employee_lookup_form", clear_on_submit=False):
    employee_id_input = st.text_input("Employee ID", key="employee_id_input", placeholder="Enter an ID from the supplied records")
    load_employee = st.form_submit_button("Load employee", type="primary", width="stretch")
if load_employee:
    st.session_state.pop("loaded_employee", None)
    st.session_state.pop("leave_advice", None)
    st.session_state.pop("leave_submission", None)
    st.session_state.pop("calendar_preview", None)
    try:
        found = lookup_employee(employee_id_input)
        if found.get("ok"):
            st.session_state["loaded_employee"] = found
            st.session_state.pop("leave_advice", None)
            st.session_state.pop("leave_submission", None)
            st.session_state.pop("calendar_preview", None)
            st.sidebar.success(f"Loaded {found['name']} · {found['location']}")
        else:
            st.sidebar.error(found.get("message", "Employee ID was not found."))
    except AdvisoryError as exc:
        st.sidebar.error(str(exc))
if _employee():
    current_employee = _employee()
    st.sidebar.caption(f"Loaded: {current_employee['name']} · {current_employee['location']}")

page.run()
