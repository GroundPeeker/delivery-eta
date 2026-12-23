import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src import train
from src.benchmark import send
from src.core import digest, HORIZON
from src.features import latest, payload, xrow
from src.monitor import cohorts
from src.replay import assigned, transition, restore
from src.service import FeatureStore, Service

ROW = dict(order_id="o1", predicted_at=1000, distance_km=100, weather="dry",
           events=[[500,600,.5]], delivered_at=91000, available_at=92000)
MODEL = dict(version="v1", schema="eta-v1", lineage={}, kind="linear",
             transform=dict(features=["distance_km","load","rain"], center=[0,0,0],
                            scale=[1,1,1], fill=.4), coef=[12,.04,18,6],
             radius=5, engine="standard")
GOOD = dict(n=200, missing=0, errors=0, p95_ms=45)


class Contract(unittest.TestCase):
    def setUp(self):
        self.store = FeatureStore([copy.deepcopy(ROW)])
        self.app = Service(MODEL,self.store)
        self.addCleanup(self.app.close)

    def call(self, p):
        code, raw = send(self.app,json.dumps(p).encode())
        return code, json.loads(raw)

    def test_late_and_future_event(self):
        before = self.call(payload(ROW))[1]["eta_hours"]
        self.store.events["o1"] += [[999,1001,1.], [1001,999,1.]]
        self.assertEqual(before,self.call(payload(ROW))[1]["eta_hours"])
        self.assertEqual(before,25)
        self.assertEqual(latest([[1000,1000,0.]],1000),0.)

    def test_validation_and_order(self):
        p = payload(ROW)
        self.assertEqual(self.call(dict(reversed(list(p.items()))))[1]["eta_hours"],25)
        for bad in (dict(p,weather="snow"),dict(p,load=.8),dict(p,distance_km=-1),
                    dict(p,distance_km=True),dict(p,distance_km=float("nan"))):
            self.assertEqual(self.call(bad)[0],422)
        del p["weather"]
        self.assertEqual(self.call(p)[0],422)

    def test_timeout(self):
        self.store.delay = .08
        code, result = self.call(payload(ROW))
        self.assertEqual((code,result["reason"]),(200,"feature_timeout"))
        self.assertTrue(result["degraded"])
        self.assertAlmostEqual(result["eta_hours"],23.2)

    def test_absent_contract_and_model(self):
        self.store.events.clear()
        self.assertEqual(self.call(payload(ROW))[1]["reason"],"feature_missing")
        self.app.switch(None)
        self.assertEqual(self.call(payload(ROW))[0],503)

    def test_artifact_swap_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp, patch("src.train.ART",Path(tmp)), patch("src.replay.ART",Path(tmp)):
            train.save("standard",MODEL)
            changed = copy.deepcopy(MODEL)
            changed["transform"]["features"].reverse()
            train.save("wrong",changed)
            with self.assertRaises(ValueError):
                train.load("wrong")
            self.app.switch(dict(train.fuse(MODEL),version="v2"))
            restore(self.app,digest(MODEL))
            _, response = self.call(payload(ROW))
            self.assertEqual(response["bundle"],digest(MODEL))
            self.assertEqual(response["version"],"v1")
            self.assertEqual(response["interval90"],[20,30])
            self.assertEqual((Path(tmp)/"active.txt").read_text().strip(),"standard")

    def test_parity(self):
        for i in range(60):
            r = dict(ROW,distance_km=i*15,weather="dry" if i%2 else "rain")
            expected = train.predict(MODEL,xrow(r,MODEL["transform"]))
            self.assertAlmostEqual(self.call(payload(r))[1]["eta_hours"],expected)
            self.assertAlmostEqual(train.predict(train.fuse(MODEL),xrow(r,MODEL["transform"])),expected)

    def test_cohorts(self):
        t = ROW["predicted_at"]+HORIZON
        for lag, known, status in [(-1,92000,"immature"),(0,t+1,"incomplete"),(0,t,"ready")]:
            stats = cohorts([dict(ROW,available_at=known)],{"o1":25},t+lag)[0]
            self.assertEqual(stats["status"],status)
            self.assertEqual(stats["mae"],0 if status=="ready" else None)

    def test_breach_streak(self):
        for bad in (dict(GOOD,errors=3),dict(GOOD,p95_ms=101)):
            state,n,_ = transition("canary",0,GOOD,bad,0)
            self.assertEqual((state,n),("canary",1))
            self.assertEqual(transition(state,n,GOOD,bad,0)[0],"rollback")
            self.assertEqual(transition(state,n,GOOD,dict(bad,n=10),0)[1:],(0,"insufficient_data"))
        self.assertEqual(transition("canary",1,GOOD,dict(GOOD,p95_ms=100,errors=2),0)[1],0)

    def test_shadow_and_stickiness(self):
        self.assertEqual(transition("shadow",0,GOOD,GOOD,0)[0],"canary")
        self.assertEqual(transition("shadow",0,GOOD,GOOD,0,False)[0],"shadow")
        self.assertEqual(transition("canary",0,GOOD,dict(GOOD,missing=11),0)[2],"feature_incident_hold")
        for i in range(500):
            self.assertEqual(assigned(str(i),.2),assigned(str(i),.2))
            if assigned(str(i),.2):
                self.assertTrue(assigned(str(i),.5))
