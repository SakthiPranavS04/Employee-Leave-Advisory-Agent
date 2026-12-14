"""Streamlit application for Project 16's synthetic leave advisory demo."""

from __future__ import annotations

import calendar
import html
from datetime import date, timedelta
from typing import Any

import streamlit as st

from leave_advisor import (
    AdvisoryError,
    WEEKEND_DAYS,
    check_leave_eligibility,
    get_employee_balances,
    get_employee_calendar,
    get_employee_requests,
    get_holidays,
    get_hr_contact_status,
    get_overview,
    get_policy_status,
    list_supported_demo_options,
    lookup_employee,
    save_leave_request,
)


st.set_page_config(page_title="People Desk · Leave Advisor", page_icon=":material/event_available:", layout="wide")

st.markdown(
    """
    <style>
      :root {
        --pd-forest: #163830;
        --pd-green: #176b55;
        --pd-green-soft: #eaf4ef;
        --pd-gold: #e5c158;
        --pd-gold-bright: #f3d578;
        --pd-ink: #18342f;
        --pd-muted: #5c7167;
        --pd-line: #dce6df;
        --pd-card: rgba(255, 255, 255, 0.92);
        --pd-shadow: 0 10px 28px rgba(22, 56, 48, 0.06);
      }

      /* Creative ambient gradient background */
      [data-testid="stAppViewContainer"] {
        background:
          radial-gradient(circle at 10% 8%, rgba(23, 107, 85, 0.12) 0%, transparent 40%),
          radial-gradient(circle at 90% 14%, rgba(229, 193, 88, 0.16) 0%, transparent 38%),
          radial-gradient(circle at 75% 88%, rgba(23, 107, 85, 0.08) 0%, transparent 42%),
          linear-gradient(150deg, #ebf3ed 0%, #f7faf6 50%, #f5f0e2 100%);
        background-attachment: fixed;
      }
      [data-testid="stHeader"] {
        background: transparent;
      }

      .block-container {
        padding-top: 1.4rem;
        padding-bottom: 3rem;
        max-width: 1380px;
      }

      /* Sidebar styling & proper ordering (brand + lookup on top, nav below) */
      [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #163830 0%, #0f2923 100%);
        border-right: 1px solid rgba(229, 193, 88, 0.2);
      }
      [data-testid="stSidebarHeader"] {
        padding: 0.45rem 0.75rem 0 !important;
        height: auto !important;
        min-height: 0 !important;
        margin-bottom: 0 !important;
      }
      [data-testid="stSidebarContent"] {
        display: flex;
        flex-direction: column;
        padding-top: 0 !important;
      }
      [data-testid="stSidebarUserContent"] {
        order: 1;
        padding-top: 0.25rem !important;
        padding-bottom: 0.4rem !important;
      }
      [data-testid="stSidebarNav"] {
        order: 2;
        padding-top: 0.15rem !important;
      }
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h1,
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2,
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3,
      [data-testid="stSidebar"] label {
        color: #edf4f0 !important;
      }
      [data-testid="stSidebarNav"] [data-testid="stNavSectionHeader"] {
        color: var(--pd-gold) !important;
        font-size: 0.72rem;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        font-weight: 700;
      }
      [data-testid="stSidebarNav"] a {
        border: none !important;
        border-radius: 10px !important;
        margin: 3px 8px !important;
        background: transparent !important;
        color: #e7f0eb !important;
        transition: background 0.18s ease;
      }
      [data-testid="stSidebarNav"] a span,
      [data-testid="stSidebarNav"] a p {
        color: #e7f0eb !important;
      }
      [data-testid="stSidebarNav"] a [data-testid="stIconMaterial"] {
        color: var(--pd-gold-bright) !important;
        border: 1px solid rgba(229, 193, 88, 0.75) !important;
        border-radius: 7px !important;
        padding: 3px !important;
        font-size: 1.05rem !important;
        line-height: 1 !important;
      }
      [data-testid="stSidebarNav"] a:hover {
        background: rgba(255, 255, 255, 0.08) !important;
      }
      [data-testid="stSidebarNav"] a[aria-current="page"] {
        background: rgba(255, 255, 255, 0.12) !important;
        color: #ffffff !important;
        font-weight: 650;
      }
      [data-testid="stSidebarNav"] a[aria-current="page"] [data-testid="stIconMaterial"] {
        border-color: var(--pd-gold-bright) !important;
        background: rgba(229, 193, 88, 0.14) !important;
      }

      .brand-wrap {
        display: flex;
        align-items: center;
        gap: 11px;
        padding: 0 0 0.55rem;
      }
      .brand-icon {
        width: 38px;
        height: 38px;
        border-radius: 10px;
        border: 1.5px solid #e5c158;
        background: rgba(229, 193, 88, 0.14);
        display: grid;
        place-items: center;
        flex-shrink: 0;
      }
      .brand-title {
        font-size: 1.08rem;
        font-weight: 700;
        color: #f5f9f6;
        letter-spacing: -0.02em;
        line-height: 1.15;
      }
      .brand-sub {
        font-size: 0.66rem;
        letter-spacing: 0.14em;
        color: #9ec0b1;
        font-weight: 600;
        text-transform: uppercase;
        margin-top: 2px;
      }

      .sidebar-profile {
        background: rgba(255, 255, 255, 0.07);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 12px;
        padding: 0.75rem 0.85rem;
        margin-top: 0.65rem;
      }
      .sidebar-profile-label {
        font-size: 0.65rem;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: #9ec0b1;
        margin-bottom: 4px;
      }
      .sidebar-profile-name {
        font-size: 0.92rem;
        font-weight: 650;
        color: #ffffff;
      }
      .sidebar-profile-meta {
        font-size: 0.78rem;
        color: #c5dad0;
        margin-top: 2px;
      }

      /* Hero */
      .hero {
        padding: 1.35rem 1.6rem;
        border: 1px solid var(--pd-line);
        border-radius: 18px;
        background: linear-gradient(120deg, #ffffff 0%, #f1f7f3 60%, #e7f2eb 100%);
        box-shadow: var(--pd-shadow);
        margin: 0.25rem 0 1.25rem;
      }
      .eyebrow {
        font-size: 0.7rem;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--pd-green);
        font-weight: 750;
      }
      .hero-title {
        font-size: clamp(1.55rem, 2.6vw, 2.15rem);
        line-height: 1.15;
        letter-spacing: -0.035em;
        color: var(--pd-ink);
        font-weight: 760;
        margin: 0.35rem 0;
      }
      .hero-copy {
        color: var(--pd-muted);
        font-size: 0.93rem;
        max-width: 760px;
        margin: 0;
      }

      /* Cards & Metrics */
      .kpi-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 14px;
        margin: 0.75rem 0 1.25rem;
      }
      .kpi-card {
        background: var(--pd-card);
        border: 1px solid var(--pd-line);
        border-radius: 14px;
        padding: 1rem 1.15rem;
        box-shadow: 0 4px 14px rgba(22, 56, 48, 0.035);
      }
      .kpi-label {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: var(--pd-muted);
        font-weight: 650;
      }
      .kpi-value {
        font-size: 1.65rem;
        font-weight: 750;
        color: var(--pd-ink);
        letter-spacing: -0.03em;
        margin-top: 0.25rem;
      }
      .kpi-sub {
        font-size: 0.76rem;
        color: var(--pd-muted);
        margin-top: 0.2rem;
      }

      .panel-card {
        background: var(--pd-card);
        border: 1px solid var(--pd-line);
        border-radius: 16px;
        padding: 1.2rem 1.3rem;
        box-shadow: 0 4px 16px rgba(22, 56, 48, 0.04);
        margin-bottom: 1rem;
      }
      .panel-title {
        font-size: 1.02rem;
        font-weight: 700;
        color: var(--pd-ink);
        margin: 0 0 0.25rem;
      }
      .panel-sub {
        font-size: 0.84rem;
        color: var(--pd-muted);
        margin: 0 0 0.9rem;
      }

      .stepper {
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
        margin: 0 0 1rem;
      }
      .step-chip {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        padding: 0.38rem 0.75rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        border: 1px solid var(--pd-line);
        background: #ffffff;
        color: var(--pd-muted);
      }
      .step-chip.active {
        border-color: var(--pd-green);
        background: var(--pd-green-soft);
        color: var(--pd-green);
      }
      .step-num {
        width: 18px;
        height: 18px;
        border-radius: 50%;
        display: inline-grid;
        place-items: center;
        font-size: 0.7rem;
        font-weight: 750;
        background: currentColor;
      }
      .step-num span {
        color: #ffffff;
      }

      .holiday-chip {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 0.3rem 0.65rem;
        border-radius: 8px;
        background: #f3effa;
        border: 1px solid #dfd3f2;
        color: #553b82;
        font-size: 0.8rem;
        margin: 0.2rem 0.35rem 0.2rem 0;
      }

      .topic-card {
        background: #ffffff;
        border: 1px solid var(--pd-line);
        border-radius: 12px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.55rem;
        font-size: 0.88rem;
        color: var(--pd-ink);
      }

      /* Calendar */
      .calendar-scroll {
        width: 100%;
        overflow-x: auto;
        border: 1px solid var(--pd-line);
        border-radius: 16px;
        background: #ffffff;
        box-shadow: var(--pd-shadow);
      }
      .month-grid {
        display: grid;
        grid-template-columns: repeat(7, minmax(92px, 1fr));
        min-width: 660px;
      }
      .weekday {
        padding: 0.7rem 0.45rem;
        background: #f4f8f5;
        color: #51685c;
        font-size: 0.73rem;
        font-weight: 750;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        text-align: center;
        border-bottom: 1px solid #e4ece6;
      }
      .day {
        min-height: 108px;
        padding: 0.48rem;
        border-right: 1px solid #edf2ee;
        border-bottom: 1px solid #edf2ee;
        background: #ffffff;
      }
      .day.weekend { background: #f7f9f7; }
      .day.outside { background: #fbfcfb; color: #b5beb8; }
      .day.today { box-shadow: inset 0 0 0 2px #176b55; background: #f5fbf8; }
      .day-number {
        font-size: 0.78rem;
        font-weight: 750;
        color: #465d51;
        margin-bottom: 0.3rem;
      }
      .entry {
        display: block;
        margin: 0.22rem 0;
        padding: 0.26rem 0.4rem;
        border-radius: 6px;
        font-size: 0.67rem;
        line-height: 1.25;
        overflow-wrap: anywhere;
        border-left: 3px solid #89948d;
        background: #f0f2f0;
        color: #46564c;
      }
      .entry.approved { border-color: #2f855a; background: #e8f5ee; color: #22543d; }
      .entry.pending { border-color: #d69e2e; background: #fef6e0; color: #744210; }
      .entry.inactive { border-color: #9ba39e; background: #eff1ef; color: #56635a; }
      .entry.holiday { border-color: #7957a6; background: #f3effa; color: #553b82; }
      .entry.preview { border: 1px dashed #176b55; background: #edf6ef; color: #1b5442; }

      .legend {
        display: flex;
        gap: 0.65rem 1.15rem;
        flex-wrap: wrap;
        margin: 0.4rem 0 1rem;
        color: var(--pd-muted);
        font-size: 0.82rem;
      }
      .legend-item {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        white-space: nowrap;
      }
      .swatch {
        width: 10px;
        height: 10px;
        border-radius: 50%;
        display: inline-block;
      }
      .swatch.approved { background: #2f855a; }
      .swatch.pending { background: #d69e2e; }
      .swatch.inactive { background: #9ba39e; }
      .swatch.holiday { background: #7957a6; }
      .swatch.preview { border: 1.5px dashed #176b55; background: #edf6ef; border-radius: 3px; }
      .swatch.weekend { background: #e5ebe6; border: 1px solid #cbd5ce; border-radius: 3px; }

      @media (max-width: 640px) {
        .block-container { padding: 1rem 0.8rem 2rem; }
        .hero { padding: 1rem; border-radius: 14px; }
        .day { min-height: 82px; padding: 0.3rem; }
        .entry { font-size: 0.6rem; }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def _employee() -> dict[str, Any] | None:
    return st.session_state.get("loaded_employee")


def _require_employee() -> dict[str, Any] | None:
    employee = _employee()
    if not employee:
        st.info("Enter an Employee ID in the sidebar to load a profile from the project dataset.")
        return None
    return employee


def _hero(kicker: str, title: str, copy: str) -> None:
    st.markdown(
        f'<div class="hero"><div class="eyebrow">{html.escape(kicker)}</div>'
        f'<div class="hero-title">{html.escape(title)}</div>'
        f'<p class="hero-copy">{html.escape(copy)}</p></div>',
        unsafe_allow_html=True,
    )


def _kpi_row(items: list[tuple[str, Any, str]]) -> None:
    cards = "".join(
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{html.escape(label)}</div>'
        f'<div class="kpi-value">{html.escape(str(value))}</div>'
        f'<div class="kpi-sub">{html.escape(sub)}</div>'
        f'</div>'
        for label, value, sub in items
    )
    st.markdown(f'<div class="kpi-grid">{cards}</div>', unsafe_allow_html=True)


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


def _render_leave_suggestions(
    employee_id: str,
    location: str,
    selected_type: str,
    start_iso: str,
    requested_days: int,
    available_days: int | float,
    shortfall_days: int | float,
) -> None:
    """Show alternative leave types and date windows using only project CSV datasets."""
    balances_res = get_employee_balances(employee_id)
    holidays_res = get_holidays(location)
    holiday_dates = {
        date.fromisoformat(h["date"])
        for h in holidays_res.get("holidays", [])
    }

    suggestions: list[str] = []

    if shortfall_days > 0:
        if available_days >= 1:
            allowed = int(available_days)
            cursor = date.fromisoformat(start_iso)
            counted = 0
            last_valid = cursor
            for _ in range(366):
                if cursor.weekday() not in WEEKEND_DAYS and cursor not in holiday_dates:
                    counted += 1
                    last_valid = cursor
                    if counted >= allowed:
                        break
                cursor += timedelta(days=1)
            if counted > 0:
                suggestions.append(
                    f"Within your current **{selected_type}** balance ({available_days} day(s)), "
                    f"you can take leave from `{start_iso}` to `{last_valid.isoformat()}` ({counted} working day(s))."
                )

        if balances_res.get("ok"):
            alternatives = [
                f"{b['leave_type']} ({b['balance_days']} days)"
                for b in balances_res["balances"]
                if b["leave_type"].casefold() != selected_type.casefold()
                and b["balance_days"] >= requested_days
            ]
            if alternatives:
                suggestions.append(
                    "Other leave types in `leave_balances.csv` with enough balance for "
                    f"{requested_days} working day(s): **{', '.join(alternatives)}**."
                )
            else:
                suggestions.append("No other leave type in `leave_balances.csv` has enough balance for this duration.")

    start_d = date.fromisoformat(start_iso)
    upcoming = [
        h for h in holidays_res.get("holidays", [])
        if date.fromisoformat(h["date"]) >= start_d
    ][:3]
    if upcoming:
        holiday_list = ", ".join(f"{h['name']} (`{h['date']}`)" for h in upcoming)
        suggestions.append(f"Upcoming **{location}** holidays in `holidays.csv` to plan around: {holiday_list}.")

    if suggestions:
        st.markdown("**Planning suggestions (from project datasets)**")
        for item in suggestions:
            st.markdown(f"- {item}")


def overview_page() -> None:
    _hero("My workspace", "Leave overview", "Summary of balances and recorded requests from the supplied project datasets.")
    employee = _require_employee()
    if not employee:
        return
    try:
        result = get_overview(employee["employee_id"])
        if not result.get("ok"):
            st.error(_employee_error(result))
            return
        _kpi_row([
            ("Employee", result["employee"]["name"], f"{result['employee']['employee_id']} · {result['employee']['location']}"),
            ("Leave categories", result["balance_count"], "From leave_balances.csv"),
            ("Recorded requests", result["request_count"], "From leave_requests.csv"),
            ("Pending approval", result["pending_request_count"], "Awaiting review in dataset"),
        ])
        st.markdown('<div class="panel-card"><div class="panel-title">Recent requests</div><div class="panel-sub">Latest rows recorded for this employee in leave_requests.csv</div>', unsafe_allow_html=True)
        if result["recent_requests"]:
            st.dataframe(result["recent_requests"], hide_index=True, use_container_width=True)
        else:
            st.info("No requests were found for this employee in the supplied request dataset.")
        st.markdown("</div>", unsafe_allow_html=True)
    except AdvisoryError as exc:
        st.error(str(exc))


def request_page() -> None:
    _hero("Employee self-service · Leave planner", "Plan time away with clarity", "Check dates against the loaded employee's supplied balance and location holiday records before saving.")
    employee = _require_employee()
    try:
        options = list_supported_demo_options()["leave_types"]
    except AdvisoryError as exc:
        options = []
        st.error(str(exc))

    advice = st.session_state.get("leave_advice")
    submitted = st.session_state.get("leave_submission")
    has_advice = bool(advice)

    step1_cls = "step-chip active" if not has_advice else "step-chip"
    step2_cls = "step-chip active" if has_advice and not (submitted and submitted.get("ok")) else "step-chip"
    step3_cls = "step-chip active" if (submitted and submitted.get("ok")) else "step-chip"
    st.markdown(
        f'<div class="stepper">'
        f'<span class="{step1_cls}"><span class="step-num"><span>1</span></span> Select dates</span>'
        f'<span class="{step2_cls}"><span class="step-num"><span>2</span></span> Review calculation</span>'
        f'<span class="{step3_cls}"><span class="step-num"><span>3</span></span> Confirm & submit</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.05, 0.95], gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Request details")
            st.caption("Leave types are read directly from leave_balances.csv.")
            with st.form("leave_advice_form", clear_on_submit=False):
                leave_type = st.selectbox(
                    "Leave type",
                    options,
                    index=None,
                    placeholder="Select a dataset leave type",
                    key="request_leave_type",
                    disabled=has_advice,
                )
                date_cols = st.columns(2)
                with date_cols[0]:
                    start_date = st.date_input("First day", value=None, key="request_start", format="DD-MM-YYYY", disabled=has_advice)
                with date_cols[1]:
                    end_date = st.date_input("Last day", value=None, key="request_end", format="DD-MM-YYYY", disabled=has_advice)
                check = st.form_submit_button("Check dates and balance", type="primary", use_container_width=True, disabled=not employee or has_advice)

            if has_advice and st.button("Edit request details", key="edit_request_details", use_container_width=True):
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
                    payload = {
                        "employee_id": employee["employee_id"],
                        "leave_type": leave_type,
                        "start": start_date.isoformat(),
                        "end": end_date.isoformat(),
                    }
                    st.session_state["calendar_preview"] = payload
                    try:
                        result = check_leave_eligibility(
                            employee_id=payload["employee_id"],
                            leave_type=payload["leave_type"],
                            start_date=payload["start"],
                            end_date=payload["end"],
                        )
                        if result.get("ok"):
                            st.session_state["leave_advice"] = {"payload": payload, "result": result}
                            st.rerun()
                        else:
                            st.error(_employee_error(result))
                    except AdvisoryError as exc:
                        st.error(str(exc))

    advice = st.session_state.get("leave_advice")
    with right:
        with st.container(border=True):
            st.subheader("Advisory & confirmation")
            st.caption("Policy eligibility: Undetermined — no approved policy source is available.")
            if advice:
                result = advice["result"]
                payload = advice["payload"]
                st.markdown(f"**{result['employee']['name']}** · {result['employee']['location']}")
                _kpi_row([
                    ("Working days", result["requested_working_days"], "Excludes weekends & holidays"),
                    ("Dataset balance", result["available_balance_days"], payload["leave_type"]),
                    ("Projected after", result["projected_balance_after_approval"], "If approved later"),
                ])
                if result["shortfall_days"]:
                    st.warning(
                        f"The request is {result['shortfall_days']} day(s) above the listed balance "
                        f"(projected balance: {result['projected_balance_after_approval']} days). "
                        "No alternatives are suggested without an approved policy."
                    )
                else:
                    st.success("Requested days are within the listed dataset balance. Human review is still required.")

                st.caption(result["calculation"]["calendar_assumption"])
                excluded = result["calculation"]["excluded_holidays"]
                st.markdown("**Excluded location holidays**")
                if excluded:
                    chips = "".join(
                        f'<span class="holiday-chip">{html.escape(h["name"])} · {html.escape(h["date"])}</span>'
                        for h in excluded
                    )
                    st.markdown(chips, unsafe_allow_html=True)
                else:
                    st.caption("No listed weekday holiday falls in this range.")

                sources = ", ".join(item["source"] for item in result["evidence"])
                st.caption(f"Sources: {sources}")
                _render_leave_suggestions(
                    employee_id=payload["employee_id"],
                    location=result["employee"]["location"],
                    selected_type=payload["leave_type"],
                    start_iso=payload["start"],
                    requested_days=result["requested_working_days"],
                    available_days=result["available_balance_days"],
                    shortfall_days=result["shortfall_days"],
                )
                st.divider()
                st.markdown(f"**Summary:** {payload['leave_type']} · `{payload['start']}` to `{payload['end']}` · **{result['requested_working_days']} working day(s)**")
                confirmation_key = f"confirm_request_{st.session_state.get('advice_nonce', 0)}"
                submitted = st.session_state.get("leave_submission")
                if submitted and submitted.get("ok"):
                    st.success(f"Request saved · {submitted['request_id']} · {submitted['status']}. Balance was not deducted.")
                else:
                    confirmed = st.checkbox(
                        "I confirm I want to record this request as Pending Approval. I understand this demo does not approve it.",
                        key=confirmation_key,
                    )
                    if st.button("Confirm and submit request", type="primary", disabled=not confirmed, use_container_width=True):
                        try:
                            submitted = save_leave_request(
                                employee_id=payload["employee_id"],
                                leave_type=payload["leave_type"],
                                start_date=payload["start"],
                                end_date=payload["end"],
                                confirmation=confirmed,
                            )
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
                st.info("Complete the date check on the left to view working days, balance comparison, holiday exclusions, and submission confirmation.")


def balances_page() -> None:
    _hero("My time off", "My balances", "Leave balance rows retrieved for the loaded employee from leave_balances.csv.")
    employee = _require_employee()
    if not employee:
        return
    try:
        result = get_employee_balances(employee["employee_id"])
        if not result.get("ok"):
            st.error(_employee_error(result))
            return
        st.caption(f"Source: {result['source']} · {employee['name']} ({employee['employee_id']} · {employee['location']})")
        items = [
            (balance["leave_type"], f"{balance['balance_days']} days", "Listed dataset balance")
            for balance in result["balances"]
        ]
        _kpi_row(items)
    except AdvisoryError as exc:
        st.error(str(exc))


def requests_page() -> None:
    _hero("Request history", "My requests", "Leave requests retrieved for the loaded employee from leave_requests.csv.")
    employee = _require_employee()
    if not employee:
        return
    try:
        result = get_employee_requests(employee["employee_id"])
        if not result.get("ok"):
            st.error(_employee_error(result))
            return
        rows = result["requests"]
        if not rows:
            st.info("No request rows were found for this employee in leave_requests.csv.")
            return
        approved_count = sum(1 for r in rows if r.get("status", "").casefold() == "approved")
        pending_count = sum(1 for r in rows if r.get("status", "").casefold() == "pending approval")
        _kpi_row([
            ("Total requests", result["count"], f"From {result['source']}"),
            ("Approved", approved_count, "Stored status"),
            ("Pending approval", pending_count, "Awaiting review"),
        ])
        statuses = ["All"] + sorted({r.get("status", "") for r in rows if r.get("status")})
        selected_status = st.selectbox("Filter by status", statuses, index=0)
        filtered = rows if selected_status == "All" else [r for r in rows if r.get("status") == selected_status]
        st.dataframe(filtered, hide_index=True, use_container_width=True)
    except AdvisoryError as exc:
        st.error(str(exc))


def calendar_page() -> None:
    _hero("My time off", "Leave calendar", "Monthly view of recorded leave requests and location holidays from the project datasets.")
    employee = _require_employee()
    legend = (
        "<div class='legend'>"
        "<span class='legend-item'><span class='swatch approved'></span>Approved</span>"
        "<span class='legend-item'><span class='swatch pending'></span>Pending Approval</span>"
        "<span class='legend-item'><span class='swatch inactive'></span>Rejected / cancelled / other</span>"
        "<span class='legend-item'><span class='swatch holiday'></span>Public holiday</span>"
        "<span class='legend-item'><span class='swatch preview'></span>Unsaved preview</span>"
        "<span class='legend-item'><span class='swatch weekend'></span>Weekend</span>"
        "</div>"
    )
    st.markdown(legend, unsafe_allow_html=True)

    if "calendar_month" not in st.session_state:
        now = date.today()
        st.session_state["calendar_month"] = date(now.year, now.month, 1)

    month_cols = st.columns([1, 3, 1, 1])
    with month_cols[0]:
        st.button("Previous", key="calendar_previous", on_click=_shift_calendar_month, args=(-1,), use_container_width=True)
    with month_cols[1]:
        month_value = st.date_input("Choose a date in the month", key="calendar_month", format="YYYY-MM-DD", label_visibility="collapsed")
    with month_cols[2]:
        st.button("Today", key="calendar_today", on_click=_reset_calendar_today, use_container_width=True)
    with month_cols[3]:
        st.button("Next", key="calendar_next", on_click=_shift_calendar_month, args=(1,), use_container_width=True)

    month_start = date(month_value.year, month_value.month, 1)
    st.subheader(month_start.strftime("%B %Y"))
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
        today_iso = date.today().isoformat()

        for day in days:
            iso = day.isoformat()
            in_month = day.month == month_start.month
            weekend = day.weekday() in result["weekend_days"]
            cls = "day" + (" weekend" if weekend else "") + (" outside" if not in_month else "") + (" today" if iso == today_iso else "")
            entries: list[str] = []
            holiday = holidays_by_date.get(iso)
            if holiday:
                entries.append(f"<div class='entry holiday'>{html.escape(holiday['name'])} · Holiday</div>")
                selectable[f"{iso} · {holiday['name']} · Public holiday"] = (iso, holiday["name"], "Public holiday")
            for event in request_rows:
                if event["start"] <= iso <= event["end"]:
                    status = event["status"]
                    normalized = status.casefold()
                    status_class = "approved" if normalized == "approved" else "pending" if normalized == "pending approval" else "inactive"
                    entries.append(f"<div class='entry {status_class}'>{html.escape(event['leave_type'])} · {html.escape(status)}</div>")
                    selectable[f"{iso} · {event['leave_type']} · {status} · {event['request_id']}"] = (iso, event["leave_type"], status)
            if in_month and preview and preview.get("start") <= iso <= preview.get("end"):
                entries.append(f"<div class='entry preview'>{html.escape(preview['leave_type'])} · Preview</div>")
                selectable[f"{iso} · {preview['leave_type']} · Unsaved preview"] = (iso, preview["leave_type"], "Unsaved preview")
            cells.append(f"<div class='{cls}'><div class='day-number'>{day.day}</div>{''.join(entries)}</div>")

        st.markdown(f"<div class='calendar-scroll'><div class='month-grid'>{headings}{''.join(cells)}</div></div>", unsafe_allow_html=True)
        if selectable:
            choice = st.selectbox("Inspect a calendar entry", list(selectable), key="calendar_entry_detail")
            selected = selectable[choice]
            st.info(f"Date: {selected[0]} · Type: {selected[1]} · Status: {selected[2]}")
        if not request_rows:
            st.info("No requests are present in leave_requests.csv for this employee and month.")
        st.caption(f"Sources: {', '.join(result['source'])}. Weekends follow the demo Monday–Friday assumption.")
    except AdvisoryError as exc:
        st.error(str(exc))


def policy_page() -> None:
    _hero("Advisory sources", "Policy guide", "What the supplied datasets can and cannot establish.")
    result = get_policy_status()
    st.warning(result["message"])
    st.markdown("**Policy eligibility stays undetermined.** A dataset balance comparison is not an eligibility decision or approval; no approved policy source is available to cite.")
    st.subheader("Topics requiring an approved policy source")
    cols = st.columns(2)
    for index, topic in enumerate(result["topics_to_confirm"]):
        cols[index % 2].markdown(f'<div class="topic-card">{html.escape(topic)}</div>', unsafe_allow_html=True)


def contact_page() -> None:
    _hero("Support", "Contact HR", "Only contact details supplied by an approved project source can be shown here.")
    result = get_hr_contact_status()
    st.info(result["message"])
    st.caption("No email address, phone number, approver, or escalation contact has been configured in the project datasets.")


def _shift_calendar_month(amount: int) -> None:
    current = st.session_state.get("calendar_month", date.today())
    absolute = current.year * 12 + (current.month - 1) + amount
    year, month_zero = divmod(absolute, 12)
    st.session_state["calendar_month"] = date(year, month_zero + 1, 1)


def _reset_calendar_today() -> None:
    now = date.today()
    st.session_state["calendar_month"] = date(now.year, now.month, 1)


pages = {
    "My workspace": [
        st.Page(request_page, title="New request", icon=":material/edit_calendar:", url_path="request"),
        st.Page(overview_page, title="Overview", icon=":material/dashboard:", url_path="overview"),
        st.Page(balances_page, title="My balances", icon=":material/account_balance_wallet:", url_path="balances"),
        st.Page(requests_page, title="My requests", icon=":material/list_alt:", url_path="requests"),
        st.Page(calendar_page, title="My leave calendar", icon=":material/calendar_month:", url_path="calendar"),
    ],
    "Support": [
        st.Page(policy_page, title="Policy guide", icon=":material/menu_book:", url_path="policy"),
        st.Page(contact_page, title="Contact HR", icon=":material/support_agent:", url_path="contact"),
    ],
}
page = st.navigation(pages, position="sidebar", expanded=True)

st.sidebar.markdown(
    '<div class="brand-wrap">'
    '<div class="brand-icon">'
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#f3d578" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>'
    '</svg></div>'
    '<div><div class="brand-title">People Desk</div><div class="brand-sub">Leave Advisor</div></div>'
    '</div>',
    unsafe_allow_html=True,
)

with st.sidebar.form("employee_lookup_form", clear_on_submit=False):
    employee_id_input = st.text_input("Employee ID", key="employee_id_input", placeholder="e.g. E0001")
    load_employee = st.form_submit_button("Load employee", type="primary", use_container_width=True)

if load_employee:
    st.session_state.pop("loaded_employee", None)
    st.session_state.pop("leave_advice", None)
    st.session_state.pop("leave_submission", None)
    st.session_state.pop("calendar_preview", None)
    try:
        found = lookup_employee(employee_id_input)
        if found.get("ok"):
            st.session_state["loaded_employee"] = found
            st.sidebar.success(f"Loaded {found['name']}")
        else:
            st.sidebar.error(found.get("message", "Employee ID was not found."))
    except AdvisoryError as exc:
        st.sidebar.error(str(exc))

if _employee():
    current_employee = _employee()
    st.sidebar.markdown(
        f'<div class="sidebar-profile">'
        f'<div class="sidebar-profile-label">Active profile</div>'
        f'<div class="sidebar-profile-name">{html.escape(current_employee["name"])}</div>'
        f'<div class="sidebar-profile-meta">{html.escape(current_employee["employee_id"])} · {html.escape(current_employee["location"])}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

page.run()
