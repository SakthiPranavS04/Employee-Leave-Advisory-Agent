import csv
import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path

from leave_advisor import (
    AdvisoryError,
    calculate_leave_days,
    check_leave_eligibility,
    get_holidays,
    get_employee_calendar,
    get_leave_balance,
    list_supported_demo_options,
    lookup_employee,
    save_leave_request,
)


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


class LeaveAdvisoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self.temp.name)
        self.balance_file = self.tmp / "leave_balances.csv"
        self.holiday_file = self.tmp / "holidays.csv"
        self.request_file = self.tmp / "leave_requests.csv"
        shutil.copyfile(DATA / "leave_balances.csv", self.balance_file)
        shutil.copyfile(DATA / "holidays.csv", self.holiday_file)
        shutil.copyfile(DATA / "leave_requests.csv", self.request_file)

        with self.balance_file.open(encoding="utf-8", newline="") as f:
            self.employee = next(csv.DictReader(f))

    def tearDown(self):
        self.temp.cleanup()

    def test_supplied_csv_schemas_and_counts(self):
        self.assertEqual(len(list_supported_demo_options()["leave_types"]), 10)
        with self.balance_file.open(encoding="utf-8", newline="") as f:
            self.assertEqual(sum(1 for _ in csv.DictReader(f)), 15000)
        with self.holiday_file.open(encoding="utf-8", newline="") as f:
            self.assertEqual(sum(1 for _ in csv.DictReader(f)), 120)
        with self.request_file.open(encoding="utf-8", newline="") as f:
            requests = list(csv.DictReader(f))
            self.assertGreater(len(requests), 0)
            self.assertEqual(len({row["request_id"] for row in requests}), len(requests))

    def test_employee_lookup_and_unknown_employee(self):
        found = lookup_employee(self.employee["employee_id"], balance_file=self.balance_file)
        self.assertTrue(found["ok"])
        missing = lookup_employee("UNKNOWN-PROJECT16", balance_file=self.balance_file)
        self.assertEqual(missing["code"], "employee_not_found")

    def test_balance_lookup(self):
        result = get_leave_balance(self.employee["employee_id"], self.employee["leave_type"], balance_file=self.balance_file)
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(result["balance_days"], 0)
        missing = get_leave_balance(self.employee["employee_id"], "UNLISTED-TYPE", balance_file=self.balance_file)
        self.assertEqual(missing["code"], "balance_not_found")

    def test_holiday_lookup_and_holiday_exclusion(self):
        calendar = get_holidays(self.employee["location"], holiday_file=self.holiday_file)
        self.assertTrue(calendar["ok"])
        self.assertTrue(calendar["holidays"])
        weekday_holiday = next(h for h in calendar["holidays"]
                               if __import__("datetime").date.fromisoformat(h["date"]).weekday() < 5)
        result = calculate_leave_days(weekday_holiday["date"], weekday_holiday["date"], calendar["holidays"])
        self.assertEqual(result["requested_working_days"], 0)
        self.assertEqual(len(result["excluded_holidays"]), 1)

    def test_unknown_location_calendar(self):
        result = get_holidays("UNKNOWN-LOCATION", holiday_file=self.holiday_file)
        self.assertFalse(result["ok"])
        self.assertEqual(result["code"], "holiday_calendar_not_found")

    def test_empty_request_file_is_initialized_with_original_schema(self):
        self.request_file.write_bytes(b"")
        result = save_leave_request(self.employee["employee_id"], self.employee["leave_type"],
                                    "2040-01-02", "2040-01-03", confirmation=True,
                                    request_file=self.request_file, balance_file=self.balance_file,
                                    holiday_file=self.holiday_file)
        self.assertTrue(result["saved"])
        with self.request_file.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, ["request_id", "employee_id", "leave_type", "start", "end", "days", "status"])
            self.assertEqual(len(list(reader)), 1)

    def test_bad_csv_header_is_rejected(self):
        bad = self.tmp / "bad_balances.csv"
        bad.write_text("employee_id,name,location,leave_type\n", encoding="utf-8")
        with self.assertRaisesRegex(AdvisoryError, "missing required columns"):
            get_leave_balance(self.employee["employee_id"], self.employee["leave_type"], balance_file=bad)

    def test_weekend_only_range_uses_disclosed_demo_rule(self):
        result = calculate_leave_days("2026-12-12", "2026-12-13", [])
        self.assertEqual(result["requested_working_days"], 0)
        self.assertIn("not a confirmed company workweek", result["calendar_assumption"])

    def test_weekend_only_advice_is_rejected(self):
        with self.assertRaisesRegex(AdvisoryError, "no working days"):
            check_leave_eligibility(self.employee["employee_id"], self.employee["leave_type"],
                                    "2026-12-12", "2026-12-13",
                                    balance_file=self.balance_file, holiday_file=self.holiday_file)

    def test_personal_calendar_is_scoped_and_contains_location_holidays(self):
        result = get_employee_calendar(self.employee["employee_id"], "2027-03",
                                       balance_file=self.balance_file, request_file=self.request_file,
                                       holiday_file=self.holiday_file)
        self.assertTrue(result["ok"])
        with self.request_file.open(encoding="utf-8", newline="") as f:
            supplied = list(csv.DictReader(f))
        allowed_ids = {row["request_id"] for row in supplied
                       if row["employee_id"].casefold() == self.employee["employee_id"].casefold()
                       and row["start"][:7] <= "2027-03" <= row["end"][:7]}
        self.assertTrue({row["request_id"] for row in result["requests"]}.issubset(allowed_ids))
        self.assertTrue(all(row["date"].startswith("2027-03") for row in result["holidays"]))
        self.assertEqual(result["weekend_days"], [5, 6])

    def test_balance_result_contains_projected_value_without_deduction(self):
        result = check_leave_eligibility(self.employee["employee_id"], self.employee["leave_type"],
                                         "2040-01-02", "2040-01-03",
                                         balance_file=self.balance_file, holiday_file=self.holiday_file)
        self.assertEqual(result["projected_balance_after_approval"],
                         result["available_balance_days"] - result["requested_working_days"])

    def test_invalid_and_reversed_dates(self):
        with self.assertRaisesRegex(AdvisoryError, "valid date"):
            calculate_leave_days("not-a-date", "2026-12-13", [])
        with self.assertRaisesRegex(AdvisoryError, "cannot be earlier"):
            calculate_leave_days("2026-12-14", "2026-12-13", [])

    def test_balance_shortfall_is_not_full_policy_eligibility(self):
        result = check_leave_eligibility(self.employee["employee_id"], self.employee["leave_type"],
                                         "2040-01-02", "2040-12-31",
                                         balance_file=self.balance_file, holiday_file=self.holiday_file)
        self.assertTrue(result["ok"])
        self.assertEqual(result["policy_eligibility"], "undetermined")
        self.assertGreater(result["shortfall_days"], 0)
        self.assertTrue(result["human_review_required"])

    def test_no_save_without_explicit_confirmation(self):
        before = hashlib.sha256(self.request_file.read_bytes()).digest()
        result = save_leave_request(self.employee["employee_id"], self.employee["leave_type"],
                                    "2040-01-02", "2040-01-02", confirmation=False,
                                    request_file=self.request_file, balance_file=self.balance_file,
                                    holiday_file=self.holiday_file)
        self.assertFalse(result["saved"])
        self.assertEqual(before, hashlib.sha256(self.request_file.read_bytes()).digest())

    def test_existing_duplicate_is_prevented(self):
        with self.request_file.open(encoding="utf-8", newline="") as f:
            existing = next(csv.DictReader(f))
        result = save_leave_request(existing["employee_id"], existing["leave_type"], existing["start"], existing["end"],
                                    confirmation=True, request_file=self.request_file,
                                    balance_file=self.balance_file, holiday_file=self.holiday_file)
        self.assertEqual(result["code"], "duplicate_request")
        self.assertTrue(result["duplicate_prevented"])

    def test_confirmed_submission_is_pending_unique_and_does_not_change_balance(self):
        balance_before = hashlib.sha256(self.balance_file.read_bytes()).digest()
        result = save_leave_request(self.employee["employee_id"], self.employee["leave_type"],
                                    "2040-01-02", "2040-01-03", confirmation=True,
                                    request_file=self.request_file, balance_file=self.balance_file,
                                    holiday_file=self.holiday_file)
        self.assertTrue(result["saved"])
        self.assertEqual(result["status"], "Pending Approval")
        self.assertFalse(result["balance_deducted"])
        with self.request_file.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        matches = [r for r in rows if r["request_id"] == result["request_id"]]
        self.assertEqual(len(matches), 1)
        self.assertEqual(self.request_file.read_text(encoding="utf-8").splitlines()[0],
                         "request_id,employee_id,leave_type,start,end,days,status")
        self.assertEqual(balance_before, hashlib.sha256(self.balance_file.read_bytes()).digest())
        duplicate = save_leave_request(self.employee["employee_id"], self.employee["leave_type"],
                                       "2040-01-02", "2040-01-03", confirmation=True,
                                       request_file=self.request_file, balance_file=self.balance_file,
                                       holiday_file=self.holiday_file)
        self.assertEqual(duplicate["code"], "duplicate_request")
        self.assertEqual(sum(r["request_id"] == result["request_id"] for r in rows), 1)

    def test_invalid_balance_data_is_rejected(self):
        rows = []
        with self.balance_file.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames
            rows = list(reader)
        rows[0]["balance_days"] = "not-a-number"
        with self.balance_file.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
        with self.assertRaisesRegex(AdvisoryError, "balance value is invalid"):
            get_leave_balance(self.employee["employee_id"], self.employee["leave_type"], balance_file=self.balance_file)


if __name__ == "__main__":
    unittest.main()
