"""Small dense least squares with pivoting, and split conformal calibration."""
import json
import math
from statistics import median, fmean
from src.core import ART, FEATURES, C, digest, dump
from src.features import design, learn, xrow, target


def solve(rows):
    # Normal equations are small (at most 10 columns) and standardized.
    matrix = None
    for x, y in rows:
        if matrix is None:
            matrix = [[0.] * (len(x)+1) for _ in x]
        xy = x + [y]
        for i, v in enumerate(x):
            for j, w in enumerate(xy):
                matrix[i][j] += v*w
    for i in range(len(matrix)):
        k = max(range(i, len(matrix)), key=lambda j: abs(matrix[j][i]))
        matrix[i], matrix[k] = matrix[k], matrix[i]
        pivot = matrix[i][i]
        if abs(pivot) < 1e-10:
            raise ValueError("Singular design")
        matrix[i] = [a/pivot for a in matrix[i]]
        for j, row in enumerate(matrix):
            if j != i:
                matrix[j] = [a-row[i]*b for a, b in zip(row, matrix[i])]
    return [row[-1] for row in matrix]


def fit(rows, kind, version, lineage):
    transform = learn(rows)
    if kind == "median":
        coef = [median(target(r) for r in rows)]
    else:
        coef = solve((design(xrow(r, transform), transform, kind), target(r)) for r in rows)
    return dict(version=version, schema="eta-v1", lineage=lineage, transform=transform,
                kind=kind, coef=coef, radius=0., engine="standard")


def fuse(model):
    if model["kind"] != "linear":
        raise ValueError("Affine optimization needs the linear candidate")
    tr = model["transform"]
    w = [a/b for a, b in zip(model["coef"][1:], tr["scale"])]
    bias = model["coef"][0] - sum(a*b for a, b in zip(w, tr["center"]))
    return dict(model, engine="fused", coef=[bias, *w])


def predict(model, x):
    w = model["coef"]
    if model["engine"] == "fused":
        y = w[0] + w[1]*x[0] + w[2]*x[1] + w[3]*x[2]
    else:
        values = design(x, model["transform"], model["kind"])
        y = sum(a*b for a, b in zip(values, w))
    return max(1., min(168., y))


def interval(model, hours):
    return max(1., hours-model["radius"]), min(168., hours+model["radius"])


def errors(model, rows):
    return [target(r)-predict(model, xrow(r, model["transform"])) for r in rows]


def calibrate(model, rows):
    residuals = sorted(map(abs, errors(model, rows)))
    rank = math.ceil(.9*(len(rows)+1))
    return dict(model, radius=residuals[rank-1])


def ladder(rows, valid, lineage):
    models, comparison = {}, []
    for kind in ("median", "linear", "quadratic"):
        model = fit(rows, kind, "v1", lineage)
        models[kind] = model
        err = errors(model, valid)
        loss = fmean(map(abs, err))
        comparison.append(dict(model=kind, n=len(err), mae=loss,
                               late_n=sum(e > 0 for e in err)))
        if kind == "median" or best-loss >= C["quality"]["min_complex_gain"]:
            choice, best = kind, loss
    return models, comparison, choice


def save(name, model):
    dump(ART / (name+".json"), dict(bundle=model, checksum=digest(model)))


def load(name):
    record = json.loads((ART / (name+".json")).read_text())
    m = record["bundle"]
    t = m["transform"]
    if record["checksum"] != digest(m) or t["features"] != FEATURES or m["schema"] != "eta-v1":
        raise ValueError("Incompatible artifact")
    if (m["engine"] not in ("standard", "fused") or
            (m["engine"] == "fused" and m["kind"] != "linear") or
            len(m["coef"]) != {"median":1, "linear":4, "quadratic":10}.get(m["kind"])
            or len(t["center"]) != 3 or len(t["scale"]) != 3 or min(t["scale"]) <= 0
            or not 0 <= t["fill"] <= 1 or m["radius"] <= 0):
        raise ValueError("Invalid model")
    return m
