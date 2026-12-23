"""Actual HTTP over local socket pairs, one worker and an open-loop schedule."""
import gc
from http.client import HTTPResponse
import json
import socket
from statistics import median
from time import perf_counter, perf_counter_ns, sleep
import tracemalloc
from types import SimpleNamespace
from src.core import C, ART, table, p95
from src.features import payload, xrow
from src.service import Handler, Service, FeatureStore
from src.train import predict, load


def send(app, body):
    client, server = socket.socketpair()
    with client, server:
        client.settimeout(2)
        server.settimeout(2)
        client.sendall(b"POST /predict HTTP/1.0\r\nHost: local\r\nContent-Type: application/json\r\nContent-Length: "
                       + str(len(body)).encode() + b"\r\n\r\n" + body)
        Handler(server, ("local", 0), SimpleNamespace(app=app))
        with HTTPResponse(client) as res:
            res.begin()
            return res.status, res.read()


def bench(name, rows):
    cfg = C["load_test"]
    model = load(name)
    app = Service(model, FeatureStore(rows))
    bodies = [json.dumps(payload(r)).encode() for r in rows]
    xs = [xrow(r, model["transform"]) for r in rows]
    raw, micro = [], []
    for repeat in range(cfg["repeats"]):
        for b in bodies[:cfg["warmup"]]:
            send(app, b)
        start = perf_counter()
        for i in range(cfg["calls"]):
            scheduled = start+i/cfg["rps"]
            sleep(max(0., scheduled-perf_counter()))
            called = perf_counter()
            code, body = send(app, bodies[i])
            end = perf_counter()
            reply = json.loads(body)
            raw.append(dict(model=name, repeat=repeat, i=i, code=code,
                            degraded=reply.get("degraded", True),
                            planned_ms=(scheduled-start)*1000, finish_ms=(end-start)*1000,
                            call_ms=(end-called)*1000, total_ms=(end-scheduled)*1000))
        for x in xs[:cfg["warmup"]]:
            predict(model, x)
        for i in range(1000):
            x = xs[i % len(xs)]
            t = perf_counter_ns()
            predict(model, x)
            micro.append(dict(model=name, repeat=repeat, i=i, ns=perf_counter_ns()-t))
    app.close()
    gc.collect()
    tracemalloc.start()
    copy = load(name)
    tracemalloc.reset_peak()
    for i in range(100):
        predict(copy, xs[i])
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    table("http_"+name+".csv", raw)
    table("model_"+name+".csv", micro)
    times = [r["total_ms"] for r in raw]
    durations = [r["ns"] for r in micro]
    tails = [p95([r["total_ms"] for r in raw if r["repeat"] == k]) for k in range(cfg["repeats"])]
    errors = sum(r["code"] != 200 for r in raw)
    degraded = sum(r["degraded"] for r in raw)
    offered = cfg["calls"]*1000/max(r["finish_ms"] for r in raw)
    return dict(model=name, n=len(raw), min_completed_rps=min(cfg["rps"],offered), bytes=(ART/(name+".json")).stat().st_size,
                traced_bytes=retained, peak_bytes=peak, median_ns=median(durations),
                p95_ns=p95(durations), http_median_ms=median(times), http_p95_ms=p95(times),
                worst_run_p95_ms=max(tails), errors=errors, degraded=degraded,
                passed=max(tails)<=cfg["p95_ms"] and not errors and not degraded)
