import math
import random
from statistics import fmean
from src.core import C
from src.features import xrow, target
from src.train import predict, interval, errors


def evaluate(model, rows, name):
    groups = {k: [] for k in ("all", "far", "rain", "busy")}
    for r in rows:
        x = xrow(r, model["transform"])
        y, hat = target(r), predict(model, x)
        lo, hi = interval(model, hat)
        item = (y-hat, lo <= y <= hi, hi-lo)
        groups["all"].append(item)
        if x[0] >= C["slices"]["far_km"]:
            groups["far"].append(item)
        if x[2]:
            groups["rain"].append(item)
        if x[1] >= C["slices"]["busy_load"]:
            groups["busy"].append(item)
    report = []
    for group, values in groups.items():
        residuals, hits, widths = zip(*values)
        late = [e for e in residuals if e > 0]
        report.append(dict(model=name, slice=group, n=len(values),
                           mae=fmean(map(abs, residuals)), late_n=len(late),
                           late_rate=len(late)/len(values), mean_late_h=fmean(late) if late else 0,
                           covered=sum(hits), coverage=fmean(hits), width_h=fmean(widths)))
    return report


def passes(report):
    q = C["quality"]
    full = report[0]
    return (full["mae"] <= q["max_mae"] and full["coverage"] >= q["min_coverage"]
            and full["width_h"] <= q["max_width"]
            and all(row["mae"] <= q["max_slice_mae"] for row in report[1:]))


def paired(base, candidate, rows):
    diff = [abs(a)-abs(b) for a,b in zip(errors(base,rows), errors(candidate,rows))]
    rng = random.Random(C["seed"])
    samples = sorted(fmean(rng.choices(diff, k=len(diff))) for _ in range(C["bootstrap"]))

    def quantile(q):
        x = (len(samples)-1)*q
        left = int(x)
        return samples[left] + (x-left)*(samples[math.ceil(x)]-samples[left])
    return dict(unit="order", n=len(rows), repeats=len(samples), gain=fmean(diff),
                low=quantile(.025), high=quantile(.975))
