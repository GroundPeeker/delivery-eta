import csv
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = json.loads((ROOT / "config.json").read_text())
OUT = ROOT / "reports"
ART = ROOT / "artifacts"
DAY = 86400
START = int(datetime.fromisoformat(C["origin"]).timestamp())
HORIZON = C["maturity_hours"] * 3600
FEATURES = ["distance_km", "load", "rain"]


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def table(name, rows):
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(obj):
    return sha(json.dumps(obj, sort_keys=True, allow_nan=False).encode())


def p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def code_id():
    paths = [ROOT / name for name in ("config.json", "run.py", "PROTOCOL.md")]
    for folder in ("src", "data", "tests"):
        paths.extend(sorted((ROOT / folder).glob("*.py")))
    return digest({str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths})
