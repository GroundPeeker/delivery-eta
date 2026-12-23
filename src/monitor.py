import math
from collections import defaultdict
from statistics import fmean
from src.core import DAY, HORIZON, iso, p95
from src.features import target


def psi(reference, batch):
    def dist(rows):
        bins = [.5]*10
        for row in rows:
            bins[min(9, int(row["distance_km"]//100))] += 1
        return [v/sum(bins) for v in bins]
    return sum((q-p)*math.log(q/p) for p,q in zip(dist(reference),dist(batch)))


def health(records, version):
    rows = [r for r in records if r["version"] == version]
    n = len(rows)
    return dict(n=n, errors=sum(r["code"] != 200 for r in rows),
                missing=sum(r["degraded"] for r in rows),
                p95_ms=p95([r["latency_ms"] for r in rows]) if n else None)


def cohorts(rows, forecasts, cutoff):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["predicted_at"]//DAY].append(row)
    result = []
    for day, group in sorted(grouped.items()):
        known = sum(r["available_at"] <= cutoff for r in group)
        status = "ready"
        if any(r["predicted_at"]+HORIZON > cutoff for r in group):
            status = "immature"
        elif known < len(group):
            status = "incomplete"
        ready = status == "ready"
        loss = [abs(target(r)-forecasts[r["order_id"]]) for r in group
                if forecasts.get(r["order_id"]) is not None] if ready else []
        result.append(dict(as_of=iso(cutoff), cohort=iso(day*DAY)[:10], n=len(group),
                           known=known, coverage=known/len(group), status=status,
                           evaluated=len(loss), mae=fmean(loss) if loss else None))
    return result
