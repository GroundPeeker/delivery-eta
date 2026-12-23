from src.core import C, digest
from src.train import fit, calibrate, fuse, save, load
from src.evaluate import evaluate, passes
from src.benchmark import bench


def update(current, rows, calibration, gate, lineage, workload):
    # A missing warehouse snapshot should not be learned as a genuine feature.
    clean = [r for r in rows if r["events"]]
    proposed = fit(clean, "linear", "v3", lineage)
    proposed = calibrate(proposed, calibration)
    if current["engine"] == "fused":
        proposed = fuse(proposed)
    save("update", proposed)
    candidate = load("update")
    before = evaluate(current, gate, "incumbent")
    after = evaluate(candidate, gate, "update")
    perf = bench("update", workload)
    delta = after[0]["mae"] - before[0]["mae"]
    approved = passes(after) and delta <= C["quality"]["max_regression"] and perf["passed"]
    result = dict(train_n=len(clean), excluded=len(rows)-len(clean), mae_delta=delta,
                  quality_pass=passes(after), service_pass=perf["passed"],
                  status="eligible_for_shadow" if approved else "rejected",
                  active=digest(current), proposed=digest(candidate))
    return result, before+after, perf
