import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import urlencode

import joblib

from flight_explorer.web import create_app
from flight_explorer.train import train_artifact
from test_explorer import flights
from tests_support import request


class WebsiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = train_artifact(flights(), "2025-05-31", min_samples=10)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "flight.joblib"
        joblib.dump(self.bundle, self.path)
        self.app = create_app(self.path)
        self.query = {"origin": "LAX", "destination": "JFK", "date": "2026-01-05", "window": "Any time"}

    def test_frontend_and_assets_are_served(self):
        for path, content_type in [("/", "text/html"), ("/website/app.js", "javascript"), ("/styles/app.css", "text/css"), ("/sunsetview.png", "image/png")]:
            status, headers, body = request(self.app, path)
            self.assertEqual(status, "200 OK")
            self.assertIn(content_type, headers["Content-Type"])
            self.assertTrue(body)
            if path == "/":
                self.assertIn(b'id="route-search"', body)

    def test_options_use_actual_bundle_coverage_and_formatted_labels(self):
        status, _, body = request(self.app, "/api/options")
        self.assertEqual(status, "200 OK")
        result = json.loads(body)
        self.assertEqual(result["origins"], ["LAX"])
        self.assertIn("JFK", result["destinations"])
        self.assertIn({"value": "0600-0659", "label": "6:00 AM to 6:59 AM"}, result["windows"])

    def test_json_csv_and_linked_table_describe_the_same_options(self):
        status, headers, body = request(self.app, "/api/search", urlencode(self.query))
        self.assertEqual(status, "200 OK")
        result = json.loads(body)
        rows = result["rows"]
        self.assertLessEqual(len(rows), 10)
        self.assertEqual([r["delay_probability"] for r in rows], sorted(r["delay_probability"] for r in rows))
        self.assertEqual(result["table_html"].count('class="result-row'), len(rows))
        downloaded = list(csv.DictReader(io.StringIO(result["csv"])))
        self.assertEqual([r["Airline"] for r in downloaded], [r["airline_name"] for r in rows])
        self.assertEqual([r["Departure window"] for r in downloaded], [r["departure_label"] for r in rows])
        self.assertNotIn(b"NaN", body)
        self.assertEqual(headers["Cache-Control"], "no-store")

    def test_invalid_filters_are_actionable_errors(self):
        for change in [{"destination": "LAX"}, {"date": "2026-02-30"}, {"date": "1900-01-01"}, {"origin": "XXX"}, {"window": "<script>"}]:
            with self.subTest(change=change):
                status, _, body = request(self.app, "/api/search", urlencode(dict(self.query, **change)))
                self.assertEqual(status, "400 Bad Request")
                self.assertTrue(json.loads(body)["message"])
        status, _, _ = request(self.app, "/api/search", urlencode(self.query) + "&origin=LAX")
        self.assertEqual(status, "400 Bad Request")

    def test_missing_route_and_unsupported_month_are_handled(self):
        status, _, body = request(self.app, "/api/search", urlencode(dict(self.query, destination="LAX", origin="LAX")))
        self.assertEqual(status, "400 Bad Request")
        status, _, body = request(self.app, "/api/search", urlencode(dict(self.query, date="2026-12-01")))
        self.assertEqual(status, "400 Bad Request")
        self.assertIn("seasonal", json.loads(body)["message"])

    def test_bundle_updates_reload_without_server_restart(self):
        request(self.app, "/api/options")
        changed = dict(self.bundle, metadata=dict(self.bundle["metadata"], training_rows=123))
        temporary = self.path.with_suffix(".tmp")
        joblib.dump(changed, temporary)
        temporary.replace(self.path)
        _, _, body = request(self.app, "/api/options")
        self.assertEqual(json.loads(body)["metadata"]["training_rows"], 123)

    def test_sparse_route_has_no_ranked_or_downloadable_results(self):
        sparse = dict(self.bundle, lookup=self.bundle["lookup"].copy())
        sparse["lookup"]["completed_samples"] = 0
        joblib.dump(sparse, self.path)
        status, _, body = request(self.app, "/api/search", urlencode(self.query))
        result = json.loads(body)
        self.assertEqual(status, "200 OK")
        self.assertEqual(result["status"], "empty")
        self.assertIn("at least 10 completed flights", result["message"])
        self.assertNotIn("table_html", result)
        self.assertNotIn("csv", result)

    def test_missing_bundle_and_private_paths(self):
        missing = create_app(self.path.with_name("missing.joblib"))
        status, _, body = request(missing, "/api/options")
        self.assertEqual(status, "503 Service Unavailable")
        self.assertIn("not ready", json.loads(body)["message"])
        for path in ["/artifacts/flight_model.joblib", "/../README.md", "/flight_explorer/web.py"]:
            self.assertEqual(request(self.app, path)[0], "404 Not Found")
        self.assertEqual(request(self.app, "/api/search", method="POST")[0], "405 Method Not Allowed")

    def test_asset_cache_revalidation(self):
        _, headers, _ = request(self.app, "/styles/app.css")
        status, _, body = request(self.app, "/styles/app.css", headers={"HTTP_IF_NONE_MATCH": headers["ETag"]})
        self.assertEqual(status, "304 Not Modified")
        self.assertEqual(body, b"")
