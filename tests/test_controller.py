import json
import math
import threading
import time
import unittest
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
from idlewise.api import Handler
from idlewise.controller import Controller,quantile
from idlewise.model import ROOT,load_model,predict,validate_pixels

DATA=json.loads((ROOT/"assets/heldout.json").read_text())
P=DATA[0]["pixels"]
class TestController(unittest.TestCase):
    def test_model(self):
        m=load_model()
        actual=sum(predict(m,x["pixels"])==x["expected"] for x in DATA)
        self.assertEqual(len(DATA),450);self.assertEqual(actual,433)
    def test_validation(self):
        for bad in [[],[True]*64,[float("nan")]*64,[1.1]*64,None,["0"]*64]:
            with self.assertRaises(ValueError):validate_pixels(bad)
    def test_quantile(self):
        self.assertEqual(quantile([1,2,3],.5),2)
        self.assertAlmostEqual(quantile([0,10],.95),9.5)
        self.assertIsNone(quantile([],0.5))
    def test_always(self):
        with Controller(policy="always") as c:
            self.assertFalse(c.infer(P)["cold"])
            self.assertEqual(c.snapshot()["starts"],1)
        self.assertFalse(c.snapshot()["worker_running"])
    def test_per_request(self):
        with Controller(policy="per_request") as c:
            self.assertTrue(c.infer(P)["cold"])
            self.assertFalse(c.snapshot()["worker_running"])
            self.assertTrue(c.infer(P)["cold"])
            self.assertEqual(c.snapshot()["starts"],2)
    def test_fixed_warm_and_expiration(self):
        with Controller(policy="fixed",fixed_ttl=.25) as c:
            self.assertTrue(c.infer(P)["cold"])
            self.assertFalse(c.infer(P)["cold"])
            end=time.monotonic()+2
            while c.snapshot()["worker_running"] and time.monotonic()<end:time.sleep(.03)
            self.assertFalse(c.snapshot()["worker_running"])
            self.assertTrue(c.infer(P)["cold"])
    def test_adaptive_bounds(self):
        with Controller(policy="adaptive",fixed_ttl=.1,min_ttl=.2,max_ttl=.4) as c:
            for i in range(3):
                row=c.infer(P);self.assertTrue(.2<=row["ttl_s"]<=.4)
    def test_metrics(self):
        with Controller(policy="per_request",slo_ms=0) as c:
            row=c.infer(P);s=c.snapshot()
            self.assertGreater(row["latency_ms"],0);self.assertEqual(s["successes"],1)
            self.assertEqual(s["slo_misses"],1);self.assertGreater(s["active_s"],0)
            self.assertGreater(s["estimated_cost_usd"],0)
    def test_invalid_request_not_counted(self):
        with Controller() as c:
            with self.assertRaises(ValueError):c.infer([])
            self.assertEqual(c.snapshot()["requests"],0)
    def test_recover_from_worker_death(self):
        with Controller(policy="always") as c:
            c.proc.kill();c.proc.wait(timeout=2)
            self.assertTrue(c.infer(P)["cold"]);self.assertEqual(c.snapshot()["starts"],2)
    def test_concurrent_queue(self):
        with Controller(policy="fixed",fixed_ttl=1.) as c:
            result=[]
            ts=[threading.Thread(target=lambda:result.append(c.infer(P))) for _ in range(6)]
            for t in ts:t.start()
            for t in ts:t.join(5)
            self.assertEqual(len(result),6);self.assertEqual(c.snapshot()["starts"],1)
            self.assertTrue(all(r["label"]==result[0]["label"] and r["queue_ms"]>=0 for r in result))
    def test_closed(self):
        c=Controller();c.close();c.close()
        with self.assertRaises(RuntimeError):c.infer(P)
    def test_http(self):
        with Controller(policy="fixed") as c,ThreadingHTTPServer(("127.0.0.1",0),Handler) as s:
            s.controller=c
            t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
            url="http://127.0.0.1:"+str(s.server_port)
            try:
                with urllib.request.urlopen(url+"/health",timeout=2) as r:self.assertTrue(json.load(r)["ready"])
                def post(p):
                    req=urllib.request.Request(url+"/predict",data=json.dumps({"pixels":p}).encode(),headers={"Content-Type":"application/json"})
                    return urllib.request.urlopen(req,timeout=2)
                with post(P) as r:self.assertIn("label",json.load(r))
                with self.assertRaises(urllib.error.HTTPError) as e:post([])
                self.assertEqual(e.exception.code,400);e.exception.close()
                with urllib.request.urlopen(url+"/metrics",timeout=2) as r:self.assertEqual(json.load(r)["successes"],1)
            finally:s.shutdown();t.join()
if __name__=="__main__":unittest.main()
