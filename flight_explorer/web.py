"""Website and same-origin JSON API. Run with python app.py."""
import argparse
import json
import mimetypes
import os
from datetime import date
from pathlib import Path
from socketserver import ThreadingMixIn
from threading import Lock
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIServer, make_server

from .model import DEFAULT_ARTIFACT, load_artifact, rank_options
from .presentation import AIRLINES, format_departure_window
from .results import render_results_table

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {"/": ROOT / "website/index.html", "/styles/tokens.css": ROOT / "styles/tokens.css",
          "/styles/app.css": ROOT / "styles/app.css", "/website/app.js": ROOT / "website/app.js",
          "/sunsetview.png": ROOT / "sunsetview.png"}


class BundleStore:
    """Reload atomically replaced bundles on their next request."""
    def __init__(self, path):
        self.path = Path(path)
        self.fingerprint = None
        self.bundle = None
        self.lock = Lock()

    def get(self):
        with self.lock:
            stat = self.path.stat()
            fingerprint = (stat.st_mtime_ns, stat.st_size)
            if self.bundle is None or fingerprint != self.fingerprint:
                bundle = load_artifact(self.path)
                self.bundle, self.fingerprint = bundle, fingerprint
            return self.bundle


def options_payload(bundle):
    lookup, meta = bundle["lookup"], bundle["metadata"]
    if lookup.empty:
        return {"status": "empty", "message": "No routes are available. Rebuild the bundle with a wider data range."}
    origins = sorted(lookup["Origin"].unique().tolist())
    windows = ["Any time"] + sorted(lookup["DepTimeBlk"].unique().tolist())
    return {"status": "ready", "origins": origins,
            "destinations": sorted(set(origins) | set(lookup["Dest"].unique())),
            "windows": [{"value": value, "label": format_departure_window(value)} for value in windows],
            "metadata": {key: meta[key] for key in ["history_start", "history_end", "training_rows", "min_samples"]}}


def search_payload(bundle, query):
    values = {}
    for name in ("origin", "destination", "date", "window"):
        entries = query.get(name, ["Any time"] if name == "window" else [])
        if len(entries) != 1 or not entries[0]:
            raise ValueError(f"Choose a valid {name}.")
        values[name] = entries[0]
    try:
        travel_date = date.fromisoformat(values["date"])
    except ValueError:
        raise ValueError("Choose a valid travel date.") from None
    if not date(2000, 1, 1) <= travel_date <= date(2100, 12, 31):
        raise ValueError("Choose a travel date between 2000 and 2100.")
    options = options_payload(bundle)
    if options["status"] == "empty":
        return options
    if values["origin"] not in options["origins"]:
        raise ValueError("Choose an origin airport from the available history.")
    if values["destination"] not in options["destinations"]:
        raise ValueError("Choose a destination airport from the available history.")
    if values["window"] not in {window["value"] for window in options["windows"]}:
        raise ValueError("Choose an available departure window.")
    if values["origin"] == values["destination"]:
        raise ValueError("Choose different origin and destination airports.")
    ranked = rank_options(bundle, values["origin"], values["destination"], travel_date, values["window"]).head(10).copy()
    if ranked.empty:
        minimum = bundle["metadata"]["min_samples"]
        return {"status": "empty", "message": f"Insufficient data for this route or window. Each option needs at least {minimum} completed flights. Try another window or route."}
    # Pandas serializes missing cause shares as JSON null, never NaN.
    rows = json.loads(ranked.drop(columns=["FlightDate"], errors="ignore").to_json(orient="records", double_precision=15))
    for row in rows:
        carrier = AIRLINES.get(row["Reporting_Airline"])
        row["airline_name"] = carrier.name if carrier else row["Reporting_Airline"]
        row["departure_label"] = format_departure_window(row["DepTimeBlk"])
    export = ranked.copy()
    export["Airline"] = [row["airline_name"] for row in rows]
    export["Departure window"] = [row["departure_label"] for row in rows]
    export = export.drop(columns=["Reporting_Airline", "DepTimeBlk", "FlightDate", "Distance"], errors="ignore")
    notes = []
    for code in dict.fromkeys(ranked.head(3)["Reporting_Airline"]):
        carrier = AIRLINES.get(code)
        if carrier and carrier.note:
            partners = [{"name": AIRLINES[c].name, "url": AIRLINES[c].website} for c in ["AA", "DL", "UA"]] if code == "YX" else []
            notes.append({"text": carrier.note, "partners": partners})
    return {"status": "ok", "rows": rows, "table_html": render_results_table(ranked),
            "csv": export.to_csv(index=False), "notes": notes}


def create_app(artifact_path=None):
    store = BundleStore(artifact_path or os.environ.get("FLIGHT_MODEL_PATH", DEFAULT_ARTIFACT))

    def application(environ, start_response):
        path = environ.get("PATH_INFO", "/")
        headers = [("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "strict-origin-when-cross-origin")]

        def respond(status, body, content_type, extra=()):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            start_response(status, headers + [("Content-Type", content_type), ("Content-Length", str(len(data)))] + list(extra))
            return [data]

        def json_response(status, payload):
            return respond(status, json.dumps(payload, allow_nan=False), "application/json; charset=utf-8", [("Cache-Control", "no-store")])

        if environ.get("REQUEST_METHOD", "GET") != "GET":
            return respond("405 Method Not Allowed", "Method not allowed", "text/plain; charset=utf-8", [("Allow", "GET")])
        if path in ASSETS:
            asset = ASSETS[path]
            try:
                stat = asset.stat()
                etag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
                asset_headers = [("ETag", etag), ("Cache-Control", "no-cache")]
                if environ.get("HTTP_IF_NONE_MATCH") == etag:
                    start_response("304 Not Modified", headers + asset_headers)
                    return []
                content_type = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
                if content_type.startswith("text/") or content_type == "application/javascript":
                    content_type += "; charset=utf-8"
                return respond("200 OK", asset.read_bytes(), content_type, asset_headers)
            except OSError:
                return respond("404 Not Found", "File not found", "text/plain; charset=utf-8")
        if path not in {"/api/options", "/api/search"}:
            return respond("404 Not Found", "Not found", "text/plain; charset=utf-8")
        try:
            bundle = store.get()
        except FileNotFoundError:
            return json_response("503 Service Unavailable", {"status": "error", "message": "Flight history is not ready. Build the model bundle with python -m flight_explorer.train, then retry."})
        except Exception:
            return json_response("503 Service Unavailable", {"status": "error", "message": "The model bundle could not be loaded. Rebuild it using the installed dependencies."})
        try:
            payload = options_payload(bundle) if path == "/api/options" else search_payload(bundle, parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True))
            return json_response("200 OK", payload)
        except ValueError as error:
            return json_response("400 Bad Request", {"status": "error", "message": str(error)})
        except Exception:
            return json_response("500 Internal Server Error", {"status": "error", "message": "The comparison could not be completed. Try again or reload the model bundle."})

    return application


class ThreadedWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with make_server(args.host, args.port, create_app(), server_class=ThreadedWSGIServer) as server:
        print(f"Flight Delay Explorer: http://{args.host}:{args.port}", flush=True)
        server.serve_forever()
