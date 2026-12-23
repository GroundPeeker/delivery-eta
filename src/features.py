import math
from statistics import median, mean, pstdev
from src.core import FEATURES, HORIZON


def payload(row):
    return {k: row[k] for k in ("order_id", "predicted_at", "distance_km", "weather")}


def validate(p):
    if type(p) is not dict or set(p) != {"order_id", "predicted_at", "distance_km", "weather"}:
        raise ValueError("schema")
    if not isinstance(p["order_id"], str) or not p["order_id"].strip():
        raise ValueError("order_id")
    if type(p["predicted_at"]) is not int or p["predicted_at"] < 0:
        raise ValueError("predicted_at")
    if type(p["distance_km"]) not in (float, int) or not 0 <= p["distance_km"] <= 1000:
        raise ValueError("distance")
    if p["weather"] not in ("dry", "rain"):
        raise ValueError("weather")


def latest(events, timestamp):
    valid = (e for e in events if e[0] <= timestamp and e[1] <= timestamp)
    event = max(valid, key=lambda e: (e[0], e[1]), default=None)
    if event is None or type(event[2]) not in (int, float) or not 0 <= event[2] <= 1:
        return None
    return event[2]


def vector(p, load, fallback):
    return (p["distance_km"], fallback if load is None else load, float(p["weather"] == "rain"))


def xrow(r, transform):
    return vector(r, latest(r["events"], r["predicted_at"]), transform["fill"])


def target(r):
    return (r["delivered_at"] - r["predicted_at"]) / 3600


def mature(r, as_of):
    return r["predicted_at"] + HORIZON <= as_of and r["available_at"] <= as_of


def learn(rows):
    available = [latest(r["events"], r["predicted_at"]) for r in rows]
    transform = dict(features=FEATURES.copy(), fill=median(v for v in available if v is not None))
    cols = list(zip(*(xrow(r, transform) for r in rows)))
    transform.update(center=list(map(mean, cols)), scale=[pstdev(c) or 1 for c in cols])
    return transform


def design(x, transform, kind):
    if kind == "median":
        return [1.]
    z = [(v-m)/s for v, m, s in zip(x, transform["center"], transform["scale"])]
    cross = [a*b for i, a in enumerate(z) for b in z[i:]] if kind == "quadratic" else []
    return [1., *z, *cross]
