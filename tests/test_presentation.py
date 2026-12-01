"""Booking destinations and clock-label edge cases."""
import unittest

from flight_explorer.presentation import AIRLINES, format_departure_window


class PresentationTests(unittest.TestCase):
    def test_all_dataset_carriers_have_official_destinations(self):
        expected = {"WN", "B6", "MQ", "UA", "OO", "F9", "G4", "OH", "AA", "YX", "DL", "HA", "NK", "AS"}
        self.assertEqual(set(AIRLINES), expected)
        self.assertEqual(AIRLINES["MQ"].website, AIRLINES["AA"].website)
        self.assertEqual(AIRLINES["OH"].website, AIRLINES["AA"].website)
        self.assertIn("skywest.com", AIRLINES["OO"].website)
        self.assertIn("spiritrestructuring.com", AIRLINES["NK"].website)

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
