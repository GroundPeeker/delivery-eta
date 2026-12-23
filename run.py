"""One command for data, evaluation, local serving experiment and recovery."""
import json
import platform
import sys
from time import perf_counter
from data.generate import generate
from src.core import C, ART, OUT, ROOT, DAY, START, HORIZON, iso, digest, dump, table, code_id
from src.train import calibrate, save, load, fuse, errors, ladder
from src.features import mature, payload
from src.evaluate import paired, evaluate, passes
from src.benchmark import bench
from src.retrain import update


def main():
    ART.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    code = code_id()
    data, hashes = generate()
    dump(OUT/"data_hashes.json", hashes)
    dump(OUT/"environment.json", dict(code=code, python=sys.version, cpu=platform.machine(),
                                     system=platform.platform(), seed=C["seed"]))
    partitions = []
    ready = {}
    for name, (a,b,c) in C["periods"].items():
        cutoff = START+c*DAY
        rows = data[name]
        ready[name] = [r for r in rows if mature(r, cutoff)]
        partitions.append(dict(split=name, start=iso(START+a*DAY), end_exclusive=iso(START+b*DAY),
                               as_of=iso(cutoff), total=len(rows), eligible=len(ready[name]),
                               excluded=len(rows)-len(ready[name]),
                               known=sum(r["available_at"]<=cutoff for r in rows)))
    table("splits.csv", partitions)
    def lineage(names):
        return dict(code=code, config=digest(C), data={n:hashes[n]["sha256_jsonl"] for n in names})
    t = perf_counter()
    models, comparison, choice = ladder(ready["train"], ready["validation"],
                                         lineage(["train","validation","calibration"]))
    table("ladder.csv", comparison)
    dump(OUT/"selection.json", dict(choice=choice, train_seconds=perf_counter()-t))
    if choice != "linear":
        raise RuntimeError("Chosen architecture requires a different optimization")
    base = calibrate(models["median"], ready["calibration"])
    standard = calibrate(models[choice], ready["calibration"])
    optimized = fuse(dict(standard, version="v2"))
    save("standard", standard)
    save("fused", optimized)
    standard, optimized = load("standard"), load("fused")
    test = ready["test"]
    gap = max(abs(x-y) for x,y in zip(errors(standard,test), errors(optimized,test)))
    check = evaluate(standard,test,"standard")
    other = evaluate(optimized,test,"fused")
    table("test.csv", evaluate(base,test,"median")+check+other)
    dump(OUT/"bootstrap.json", paired(base,standard,test))
    print("Validation", comparison, "test", check[0], flush=True)
    work = test[:120]
    measurements = []
    for name in ("standard","fused"):
        measurements.append(bench(name,work))
        table("benchmark.csv", measurements)
        print(measurements[-1], flush=True)
    a,b = measurements
    if not (passes(check) and a["passed"]):
        raise RuntimeError("Stable model failed acceptance")
    eligible = passes(other) and gap<=1e-9 and b["passed"] and b["median_ns"]<a["median_ns"]
    dump(OUT/"optimization.json", dict(max_abs_diff=gap, eligible=eligible))
    (ART/"active.txt").write_text("standard\n")
    dump(OUT/"example.json", payload(data["replay"][0]))
    dump(OUT/"control.json", data["replay"][:5])
    from src.replay import replay
    active = replay(data["replay"],ready["train"],standard,optimized,eligible)
    info, quality, perf = update(active,ready["train"]+ready["replay"],
                                 ready["update_calibration"],ready["update_gate"],
                                 lineage(["train","replay","update_calibration"]),work)
    table("update_gate.csv",quality)
    table("benchmark.csv",measurements+[perf])
    dump(OUT/"update.json",info)
    from src.summary import write_summary
    write_summary()
    print(info)


if __name__ == "__main__":
    main()
