#!/usr/bin/env python3
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import signal
import socket
import sqlite3
import threading
import time
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
TARGETS = (("1.1.1.1", 443), ("8.8.8.8", 443))
INTERVAL = 10
PROBE_TIMEOUT = 2
MAX_GAP = 2 * INTERVAL


def initialize(db):
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS periods (
            id INTEGER PRIMARY KEY,
            started_at REAL NOT NULL,
            ended_at REAL NOT NULL,
            online INTEGER NOT NULL,
            resolution TEXT
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS periods_end ON periods (ended_at)")


def reachable(target):
    try:
        with socket.create_connection(target, timeout=PROBE_TIMEOUT):
            return True
    except OSError:
        return False


def record_check(db, checked_at, online, first_check=False):
    with db:
        previous = db.execute("SELECT * FROM periods ORDER BY id DESC LIMIT 1").fetchone()
        if previous and checked_at <= previous["ended_at"]:
            return  # A backwards clock adjustment must not overwrite existing history.

        if previous:
            interrupted = first_check or checked_at - previous["ended_at"] > MAX_GAP
            if interrupted:
                db.execute("UPDATE periods SET resolution = 'interrupted' WHERE id = ?",
                           (previous["id"],))
            else:
                db.execute("UPDATE periods SET ended_at = ?, resolution = ? WHERE id = ?",
                           (checked_at, None if previous["online"] == online else "changed",
                            previous["id"]))
                if previous["online"] == online:
                    return

        db.execute("INSERT INTO periods (started_at, ended_at, online) VALUES (?, ?, ?)",
                   (checked_at, checked_at, online))


def history(db, hours, now):
    start = now - hours * 3600
    periods = [dict(row) for row in db.execute("""SELECT started_at, ended_at, online, resolution
        FROM periods WHERE ended_at >= ? AND started_at <= ? ORDER BY started_at""", (start, now))]
    latest = periods[-1] if periods else None
    status = "unobserved"
    if latest and latest["resolution"] is None:
        if now - latest["ended_at"] <= MAX_GAP:
            status = "online" if latest["online"] else "offline"
        else:
            latest["resolution"] = "interrupted"
    return {"start": start, "end": now, "status": status, "periods": periods}


def dashboard_handler(database, page):
    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            request = urlsplit(self.path)
            if request.path == "/":
                content, content_type = page, "text/html; charset=utf-8"
            elif request.path == "/api/history":
                hours = {"": 24, "hours=24": 24, "hours=168": 168, "hours=720": 720}.get(request.query)
                if hours is None:
                    self.send_error(400, "Choose a supported time range")
                    return
                with closing(sqlite3.connect(database)) as db:
                    db.row_factory = sqlite3.Row
                    content = json.dumps(history(db, hours, time.time())).encode()
                content_type = "application/json"
            else:
                self.send_error(404)
                return

            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format, *args):
            pass  # The dashboard polls for updates while open.

    return DashboardHandler


def main():
    parser = argparse.ArgumentParser(description="Monitor internet connectivity and serve a local dashboard.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--database", type=Path, default=ROOT / "connectivity.sqlite3")
    args = parser.parse_args()
    database = args.database.resolve()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    page = (ROOT / "dashboard.html").read_bytes()
    with closing(sqlite3.connect(database)) as db:
        db.row_factory = sqlite3.Row
        initialize(db)
        with ThreadingHTTPServer(("127.0.0.1", args.port), dashboard_handler(database, page)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            print(f"Dashboard: http://127.0.0.1:{server.server_port}", flush=True)
            first_check = True
            try:
                with ThreadPoolExecutor(max_workers=len(TARGETS)) as probes:
                    while not stop.is_set():
                        started = time.monotonic()
                        checked_at = time.time()
                        results = list(probes.map(reachable, TARGETS))
                        online = any(results)
                        record_check(db, checked_at, online, first_check)
                        first_check = False
                        stop.wait(max(0, INTERVAL - (time.monotonic() - started)))
            finally:
                server.shutdown()


if __name__ == "__main__":
    main()
