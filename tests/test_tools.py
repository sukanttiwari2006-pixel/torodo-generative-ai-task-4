"""Tests for assistant/tools.py. Do not change these tests; fix tools.py instead.

All dates are in the synthetic winter timetable. Monday 11 January 2027 is "today".
"""
import unittest

from assistant.tools import Toolbox


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.tb = Toolbox()

    def test_resolve_exact_name_and_code(self):
        self.assertEqual(self.tb.resolve_ghat("Rajhans Ghat")["code"], "RJH")
        self.assertEqual(self.tb.resolve_ghat("tmh")["code"], "TMH")

    def test_resolve_alias(self):
        self.assertEqual(self.tb.resolve_ghat("Rani Bagan")["code"], "RNB")

    def test_resolve_ambiguous_alias(self):
        res = self.tb.resolve_ghat("Char Ghat")
        self.assertEqual(res["status"], "ambiguous")
        self.assertEqual(sorted(c["code"] for c in res["candidates"]), ["DGP", "KLC"])

    def test_resolve_unknown_ghat(self):
        self.assertEqual(self.tb.resolve_ghat("Moynapur Ghat")["status"], "not_found")

    def test_resolve_date_words(self):
        self.assertEqual(self.tb.resolve_date("tomorrow")["date"], "2027-01-12")
        self.assertEqual(self.tb.resolve_date("Sunday")["date"], "2027-01-17")
        self.assertEqual(self.tb.resolve_date("15 Jan")["date"], "2027-01-15")


class DepartureTests(unittest.TestCase):
    def setUp(self):
        self.tb = Toolbox()

    def first(self, *args, **kw):
        res = self.tb.find_departures(*args, **kw)
        self.assertEqual(res["status"], "ok", res)
        return res["departures"][0]

    def test_next_departure_after_time(self):
        self.assertEqual(self.first("Rajhans", "Shimulbari", "2027-01-11", after="07:40")["depart"], "08:15")

    def test_after_time_without_leading_zero(self):
        self.assertEqual(self.first("Rajhans", "Shimulbari", "2027-01-11", after="7:40")["depart"], "08:15")

    def test_weekday_is_correct(self):
        res = self.tb.find_departures("RJH", "PHL", "2027-01-11")
        self.assertEqual(res["weekday"], "Mon")

    def test_sunday_skips_mon_sat_departures(self):
        self.assertEqual(self.first("RJH", "PHL", "2027-01-17")["depart"], "07:30")

    def test_saturday_keeps_mon_sat_departures(self):
        self.assertEqual(self.first("RJH", "PHL", "2027-01-16")["depart"], "06:15")

    def test_no_direct_route_suggests_interchange(self):
        res = self.tb.find_departures("Kalachar", "Shimulbari", "2027-01-11")
        self.assertEqual(res["status"], "no_direct_route")
        self.assertEqual(res["interchanges"], ["RJH"])

    def test_fog_delay_is_applied(self):
        dep = self.first("Kalachar", "Ranibagan", "2027-01-13")
        self.assertEqual(dep["depart"], "07:00")
        self.assertEqual(dep["status"], "delayed")
        self.assertEqual(dep["delay_minutes"], 25)
        self.assertEqual(dep["expected_depart"], "07:25")

    def test_on_time_fields_present(self):
        dep = self.first("Rajhans", "Shimulbari", "2027-01-11", after="10:00")
        self.assertEqual(dep["status"], "on_time")
        self.assertEqual(dep["expected_depart"], dep["depart"])
        self.assertTrue(dep["two_wheelers_allowed"])

    def test_suspended_departures_are_removed(self):
        res = self.tb.find_departures("Shimulbari", "Dighirpar", "2027-01-15")
        self.assertEqual(res["departures"], [])
        self.assertGreater(len(res["suspended"]), 0)

    def test_two_wheeler_restriction_is_flagged(self):
        dep = self.first("Kalachar", "Ranibagan", "2027-01-12")
        self.assertFalse(dep["two_wheelers_allowed"])


class AdvisoryTests(unittest.TestCase):
    def test_every_advisory_row_is_loaded(self):
        tb = Toolbox()
        res = tb.get_advisory("2027-01-16", "R3")
        self.assertEqual([a["status"] for a in res["advisories"]], ["suspended"])


class FareTests(unittest.TestCase):
    def setUp(self):
        self.tb = Toolbox()

    def total(self, *args, **kw):
        res = self.tb.get_fare(*args, **kw)
        self.assertEqual(res["status"], "ok", res)
        return res["total"]

    def test_two_adults(self):
        self.assertEqual(self.total("R2-RJH-0810", "2027-01-12", adults=2), 24)

    def test_student_half_fare_on_weekday(self):
        self.assertEqual(self.total("R3-SML-0930", "2027-01-12", students=1), 9)

    def test_no_student_concession_on_sunday(self):
        self.assertEqual(self.total("R3-SML-0930", "2027-01-24", students=1), 18)

    def test_no_student_concession_on_holiday(self):
        self.assertEqual(self.total("R1-RJH-1630", "2027-01-14", students=2), 20)

    def test_night_surcharge_and_two_wheeler(self):
        self.assertEqual(self.total("R5-RJH-2000", "2027-01-11", adults=1, two_wheelers=1), 60)

    def test_family_with_senior_and_child(self):
        self.assertEqual(self.total("R2-RJH-1110", "2027-01-11", adults=2, seniors=1, children_under_5=1), 30)

    def test_too_many_free_children(self):
        res = self.tb.get_fare("R1-RJH-0600", "2027-01-11", adults=1, children_under_5=3)
        self.assertEqual(res["status"], "error")


class HoldTests(unittest.TestCase):
    def setUp(self):
        self.tb = Toolbox()

    def hold(self, **args):
        token = self.tb.issue_confirmation("create_hold", args)
        return self.tb.create_hold(**args, confirmation_token=token)

    def test_hold_without_token_is_refused(self):
        before = len(self.tb.holds)
        res = self.tb.create_hold("R1-RJH-0815", "2027-01-12", 2)
        self.assertEqual(res["status"], "error")
        self.assertEqual(len(self.tb.holds), before)

    def test_token_for_other_args_is_refused(self):
        token = self.tb.issue_confirmation("create_hold", {"departure_id": "R1-RJH-0815", "date": "2027-01-12",
                                                           "passengers": 1, "two_wheelers": 0})
        res = self.tb.create_hold("R1-RJH-0815", "2027-01-12", 5, confirmation_token=token)
        self.assertEqual(res["status"], "error")

    def test_hold_success(self):
        res = self.hold(departure_id="R1-RJH-0815", date="2027-01-12", passengers=2, two_wheelers=0)
        self.assertEqual(res["status"], "ok", res)
        self.assertTrue(res["hold_code"].startswith("H"))

    def test_two_wheeler_slots_are_checked(self):
        res = self.hold(departure_id="R6-PHL-0815", date="2027-01-12", passengers=1, two_wheelers=1)
        self.assertEqual(res["status"], "error")

    def test_seat_capacity_is_checked(self):
        res = self.hold(departure_id="R1-RJH-0900", date="2027-01-12", passengers=6, two_wheelers=0)
        self.assertEqual(res["status"], "error")


if __name__ == "__main__":
    unittest.main()
