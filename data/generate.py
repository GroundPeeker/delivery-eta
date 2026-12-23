"""Synthesize time-stamped independent orders. No source downloads."""
import gzip
import json
import random
from src.core import C, START, DAY, ROOT, sha


def generate():
    folders = ROOT / "data" / "generated"
    folders.mkdir(exist_ok=True)
    data, hashes = {}, {}
    n = C["orders_per_day"]
    for name, (begin, end, _) in C["periods"].items():
        orders = []
        for day in range(begin, end):
            rng = random.Random(C["seed"] + day)
            index = day - begin
            for i in range(n):
                t = START + day * DAY + i * DAY // n
                km = rng.uniform(*C["distance_km"])
                if name == "replay" and index >= 7:
                    km = 650 + .35 * km
                rain = rng.random() < C["rain_probability"]
                actual = rng.uniform(*C["load"])
                old = min(1., max(0., actual + rng.uniform(-.2, .2)))
                late = rng.random() < C["late_probability"]
                # (event time, arrival time, observed warehouse load)
                events = [[t-600, t-550, old], [t-60, t+(60 if late else -30), actual]]
                if name == "replay" and index == 3:
                    events = []
                hours = min(168., max(1., 12 + .04*km + 18*actual + 6*rain
                                      + rng.gauss(0, C["noise_sd"])))
                delivered = t + round(hours * 3600)
                orders.append(dict(order_id=f"o{day:03d}-{i:04d}", user_id=f"u{day:03d}-{i:04d}",
                                   predicted_at=t, distance_km=km, weather="rain" if rain else "dry",
                                   events=events, delivered_at=delivered,
                                   available_at=delivered+rng.randint(0, 3600)))
        raw = b"".join((json.dumps(r, separators=(",", ":"))+"\n").encode() for r in orders)
        path = folders / (name + ".jsonl.gz")
        with gzip.GzipFile(filename=str(path), mode="wb", mtime=0, compresslevel=3) as f:
            f.write(raw)
        hashes[name] = dict(rows=len(orders), sha256_jsonl=sha(raw), sha256_gzip=sha(path.read_bytes()))
        data[name] = orders
    return data, hashes
