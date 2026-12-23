"""Replay real prediction code with synthetic fault timing on a logical clock."""
import hashlib
import json
from src.core import ART, C, DAY, START, OUT, digest, iso, table
from src.features import payload
from src.monitor import psi, health, cohorts
from src.service import Service, FeatureStore
from src.train import load

RULE = C["release"]


def assigned(user, share):
    bucket = int.from_bytes(hashlib.sha256(user.encode()).digest()[:8], "big")
    return bucket < share*2**64


def transition(state, bad, stable, candidate, drift, eligible=True):
    min_n = RULE["min_requests"]

    def unhealthy(stats):
        return (stats["errors"]/stats["n"] > RULE["max_errors"] or
                stats["p95_ms"] > C["load_test"]["p95_ms"])

    if stable["n"] < min_n or (state in ("shadow","canary") and candidate["n"] < min_n):
        return state, 0, "insufficient_data"
    if any(m["n"] and m["missing"]/m["n"] > RULE["max_missing"] for m in (stable,candidate)):
        return state, 0, "feature_incident_hold"
    if unhealthy(stable):
        return state, 0, "stable_incident"
    if state in ("shadow","canary") and unhealthy(candidate):
        bad += 1
        if state == "canary" and bad >= RULE["bad_windows"]:
            return "rollback", bad, "auto_rollback"
        return state, bad, "technical_breach"
    if drift > RULE["psi"]:
        return state, 0, "investigate_mix"
    if state == "shadow" and eligible:
        return "canary", 0, "shadow_passed"
    if state == "rollback" and not candidate["n"]:
        return "stable", 0, "recovery_verified"
    return state, 0, "observe"


def restore(service, expected):
    previous = load("standard")
    if digest(previous) != expected:
        raise ValueError("Rollback bundle mismatch")
    service.switch(previous)
    tmp = ART/"active.tmp"
    tmp.write_text("standard\n")
    tmp.replace(ART/"active.txt")


def replay(rows, reference, base, candidate, eligible):
    store = FeatureStore(rows)
    apps = {"v1":Service(base,store), "v2":Service(candidate,store)}
    expected = digest(base)
    state, bad = "shadow", 0
    n = C["orders_per_day"]
    windows, forecasts = [], {}
    with (OUT/"decisions.jsonl").open("w") as log:
        for d in range(len(rows)//n):
            batch = rows[d*n:(d+1)*n]
            records = []
            share = RULE["share"] if state=="canary" else 0.
            for row in batch:
                version = "v2" if assigned(row["user_id"],share) else "v1"
                for v in ([version, "v2"] if state=="shadow" else [version]):
                    code, result = apps[v].handle(json.dumps(payload(row)))
                    delay = RULE["slow_ms"] if v=="v2" and d in (4,5) else (40 if v=="v1" else 45)
                    rec = dict(day=d, order_id=row["order_id"], at=row["predicted_at"],
                               assigned=version, version=result.get("version",v),
                               shadow=v!=version, bundle=result.get("bundle"),
                               degraded=result.get("degraded",False), reason=result.get("reason"),
                               latency_ms=delay, code=code, hours=result.get("eta_hours"))
                    log.write(json.dumps(rec,separators=(",",":"))+"\n")
                    records.append(rec)
                    if v == version:
                        forecasts[row["order_id"]] = rec["hours"]
            s,c = health(records,"v1"), health(records,"v2")
            shift = psi(reference,batch)
            new,bad,reason = transition(state,bad,s,c,shift,eligible)
            if reason == "auto_rollback":
                restore(apps["v1"],expected)
            windows.append(dict(day=d, end=iso(batch[0]["predicted_at"]+DAY),
                                state=state, share=share, next_state=new, reason=reason,
                                bad_streak=bad, distance_psi=shift,
                                **{"v1_"+k:v for k,v in s.items()},
                                **{"v2_"+k:v for k,v in c.items()},
                                active_stable=apps["v1"].active[1]))
            state = new
    for app in apps.values():
        app.close()
    table("rollout.csv",windows)
    start,end,ready = C["periods"]["replay"]
    table("cohorts.csv", [rec for t in (end,ready)
                          for rec in cohorts(rows,forecasts,START+t*DAY)])
    if eligible:
        assert any(w["reason"]=="auto_rollback" for w in windows)
        assert any(w["reason"]=="recovery_verified" for w in windows)
    assert any(w["reason"]=="feature_incident_hold" for w in windows)
    assert any(w["reason"]=="investigate_mix" for w in windows)
    return load((ART/"active.txt").read_text().strip())
