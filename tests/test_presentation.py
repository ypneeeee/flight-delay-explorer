"""Booking destinations and clock-label edge cases."""
import unittest

from flight_explorer.presentation import AIRLINES, format_departure_window, top_booking_links
from flight_explorer.results import render_results_table


class PresentationTests(unittest.TestCase):
    def test_result_table_caps_rows_links_names_and_sizes_top_three(self):
        import pandas as pd
        from html.parser import HTMLParser
        rows = pd.DataFrame({"Reporting_Airline": ["AA"] * 15, "DepTimeBlk": "0600-0659",
                             "delay_probability": .2, "cancellation_rate": .01,
                             "completed_samples": 100, "historical_flights": 105,
                             "historical_cause": "Late-arriving aircraft", "cause_share": .6, "cause_samples": 40})
        html = render_results_table(rows)
        self.assertEqual(html.count('class="result-row'), 10)
        for rank in (1, 2, 3):
            self.assertEqual(html.count(f'result-row rank-{rank}"'), 1)
        self.assertEqual(html.count('result-row rank-standard"'), 7)
        self.assertIn("60% of reported delay minutes", html)
        self.assertNotIn("Airline website</th>", html)

        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.urls = []
            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    self.urls.append(dict(attrs)["href"])
        parser = Links()
        parser.feed(html)
        self.assertEqual(parser.urls, [AIRLINES["AA"].website] * 10)
        self.assertEqual(html.count(">American Airlines</a>"), 10)

    def test_all_dataset_carriers_have_official_destinations(self):
        expected = {"WN", "B6", "MQ", "UA", "OO", "F9", "G4", "OH", "AA", "YX", "DL", "HA", "NK", "AS"}
        self.assertEqual(set(AIRLINES), expected)
        self.assertEqual(AIRLINES["MQ"].website, AIRLINES["AA"].website)
        self.assertEqual(AIRLINES["OH"].website, AIRLINES["AA"].website)
        self.assertIn("skywest.com", AIRLINES["OO"].website)
        self.assertIn("spiritrestructuring.com", AIRLINES["NK"].website)

    def test_links_stop_after_three_and_unknowns_are_not_invented(self):
        codes = ["AA", "DL", "WN", "UA"]
        self.assertEqual(top_booking_links(codes), [AIRLINES[c].website for c in codes[:3]] + [None])
        self.assertEqual(top_booking_links(["UNKNOWN"]), [None])

    def test_departure_labels_include_midnight_noon_and_evening(self):
        cases = {
            "0600-0659": "6:00 AM to 6:59 AM",
            "0001-0559": "12:01 AM to 5:59 AM",
            "0000-0059": "12:00 AM to 12:59 AM",
            "1200-1259": "12:00 PM to 12:59 PM",
            "1800-1859": "6:00 PM to 6:59 PM",
            "2300-2359": "11:00 PM to 11:59 PM",
            "Any time": "Any time", "invalid": "invalid", "2460-9999": "2460-9999",
        }
        for raw, expected in cases.items():
            with self.subTest(window=raw):
                self.assertEqual(format_departure_window(raw), expected)
