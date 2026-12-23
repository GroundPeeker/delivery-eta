"""ETA HTTP API. Both the benchmark and the TCP server use Handler."""
import gzip
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4
from src.core import ROOT, ART, C, digest
from src.features import latest, validate, vector
from src.train import load, predict, interval


class FeatureStore:
    def __init__(self, rows):
        self.events = {r["order_id"]: r["events"] for r in rows}
        self.delay = 0.

    def get(self, key, timestamp):
        if self.delay:
            time.sleep(self.delay)
        return latest(self.events.get(key, []), timestamp)


class Service:
    def __init__(self, model, store):
        self.store = store
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.slots = threading.BoundedSemaphore(4)
        self.switch(model)

    def switch(self, model):
        # One atomic reference: no mixing scaler, weights and interval across releases.
        self.active = (model, digest(model))

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)

    def lookup(self, p):
        if not self.slots.acquire(blocking=False):
            return None, "feature_queue_full"
        task = self.pool.submit(self.store.get, p["order_id"], p["predicted_at"])
        task.add_done_callback(lambda _: self.slots.release())
        try:
            level = task.result(timeout=C["load_test"]["timeout_ms"]/1000)
            return level, "feature_missing" if level is None else None
        except TimeoutError:
            task.cancel()
            return None, "feature_timeout"
        except OSError:
            return None, "feature_unavailable"

    def handle(self, raw):
        try:
            p = json.loads(raw)
            validate(p)
        except (ValueError, TypeError):
            return 422, {"error":"invalid_order"}
        model, checksum = self.active
        if not model:
            return 503, {"error":"unavailable"}
        level, reason = self.lookup(p)
        x = vector(p, level, model["transform"]["fill"])
        h = predict(model, x)
        return 200, dict(order_id=p["order_id"], request_id=str(uuid4()),
                         version=model["version"], bundle=checksum, eta_hours=h,
                         interval90=interval(model, h), degraded=bool(reason), reason=reason)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def send_json(self, code, result):
        body = json.dumps(result, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/health/ready":
            return self.send_json(404, {})
        ready = self.server.app.active[0] is not None
        self.send_json(200 if ready else 503, {"ready":ready})

    def do_POST(self):
        if self.path != "/predict":
            return self.send_json(404, {})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if not 0 < length <= 4096:
            return self.send_json(422, {"error":"size"})
        self.send_json(*self.server.app.handle(self.rfile.read(length)))


if __name__ == "__main__":
    source = ROOT / "data/generated/replay.jsonl.gz"
    if source.exists():
        with gzip.open(source, "rt") as f:
            store = FeatureStore(map(json.loads, f))
    else:
        store = FeatureStore(json.loads((ROOT/"reports/control.json").read_text()))
    try:
        model = load((ART / "active.txt").read_text().strip())
    except (OSError, ValueError, KeyError, TypeError):
        model = None
    with ThreadingHTTPServer(("127.0.0.1", 8080), Handler) as server:
        server.app = Service(model, store)
        try:
            server.serve_forever()
        finally:
            server.app.close()
