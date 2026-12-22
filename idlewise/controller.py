"""Real local process lifecycle, serialized queue and telemetry. No cloud calls."""
from __future__ import annotations
import collections
import json
import math
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from .model import DEFAULT_MODEL, ROOT, validate_pixels

POLICIES=("always","fixed","adaptive","per_request")

def quantile(values,q):
    if not values: return None
    a=sorted(values); i=(len(a)-1)*q
    return a[math.floor(i)] + (a[math.ceil(i)]-a[math.floor(i)])*(i-math.floor(i))

class Controller:
    def __init__(self, policy="adaptive", fixed_ttl=1., min_ttl=.2, max_ttl=3., multiplier=3.,
                 slo_ms=100., model_path=DEFAULT_MODEL, timeout=5., rate_per_hour=.60):
        if policy not in POLICIES: raise ValueError("unknown policy")
        vals=(fixed_ttl,min_ttl,max_ttl,multiplier,slo_ms,timeout,rate_per_hour)
        if any(not math.isfinite(v) or v<0 for v in vals) or max_ttl<min_ttl or timeout==0:
            raise ValueError("invalid configuration")
        self.policy=policy; self.fixed_ttl=fixed_ttl;self.min_ttl=min_ttl
        self.max_ttl=max_ttl;self.multiplier=multiplier;self.slo_ms=slo_ms
        self.model_path=Path(model_path).resolve();self.timeout=timeout;self.rate=rate_per_hour
        self.lock=threading.RLock();self.proc=None;self.lines=None
        self.timer=None;self.generation=0;self.closed=False
        self.started=None;self.expiration=None;self.previous=None;self.ema=None
        self.t0=time.monotonic();self.active=0.;self.starts=0;self.stops=0
        self.requests=0;self.errors=0;self.cold=0;self.misses=0
        self.latencies=[];self.startup_times=[];self.events=collections.deque(maxlen=300)
        self._event("controller_ready",policy=policy)
        if policy=="always":
            with self.lock:self._start()
    def _event(self,kind,**data):
        self.events.append({"at_s":round(time.monotonic()-self.t0,6),"kind":kind,**data})
    @staticmethod
    def _reader(stream, lines):
        try:
            for line in stream: lines.put(line)
        finally: lines.put(None)
    def _read(self):
        try: line=self.lines.get(timeout=self.timeout)
        except queue.Empty as exc: raise TimeoutError("worker response timed out") from exc
        if line is None: raise RuntimeError("worker exited")
        return json.loads(line)
    def _start(self):
        t=time.monotonic()
        self.proc=subprocess.Popen([sys.executable,"-m","idlewise.worker","--model",str(self.model_path)],
            cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            text=True,bufsize=1)
        self.started=t;self.starts+=1;self.lines=queue.Queue()
        threading.Thread(target=self._reader,args=(self.proc.stdout,self.lines),daemon=True).start()
        try:
            if self._read().get("ready") is not True: raise RuntimeError("invalid readiness")
        except BaseException:
            self._stop("startup_failed");raise
        ms=(time.monotonic()-t)*1000
        self.startup_times.append(ms);self._event("worker_start",startup_ms=round(ms,3),pid=self.proc.pid)
        return ms
    def _cancel_timer(self):
        self.generation+=1
        if self.timer is not None:self.timer.cancel();self.timer=None
        self.expiration=None
    def _stop(self, reason):
        self._cancel_timer()
        if self.proc is None:return
        proc=self.proc
        try:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=1.)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
        finally:
            self.active+=time.monotonic()-self.started
            self.stops+=1
            self._event("worker_stop",reason=reason,pid=proc.pid)
            self.proc=None;self.started=None;self.lines=None
            if proc.stdin:proc.stdin.close()
            if proc.stdout:proc.stdout.close()
    def _timer_expire(self,generation):
        with self.lock:
            if generation==self.generation and self.proc is not None:self._stop("idle_timeout")
    def _ttl(self):
        if self.policy=="always":return None
        if self.policy=="per_request":return 0.
        if self.policy=="fixed":return self.fixed_ttl
        gap=self.ema if self.ema is not None else self.fixed_ttl
        return max(self.min_ttl,min(self.max_ttl,self.multiplier*gap))
    def _schedule(self,ttl):
        if ttl is None:return
        if ttl==0:self._stop("per_request");return
        self.expiration=time.monotonic()+ttl
        generation=self.generation
        self.timer=threading.Timer(ttl,self._timer_expire,args=(generation,))
        self.timer.daemon=True;self.timer.start()
    def infer(self,pixels):
        validate_pixels(pixels)
        arrival=time.monotonic()
        with self.lock:
            if self.closed:raise RuntimeError("controller closed")
            entered=time.monotonic()
            if self.expiration is not None and entered>=self.expiration:self._stop("expired_before_request")
            self._cancel_timer()
            if self.proc is not None and self.proc.poll() is not None:self._stop("worker_exited")
            gap=None if self.previous is None else max(0.,arrival-self.previous)
            if gap is not None:self.ema=gap if self.ema is None else .75*self.ema+.25*gap
            self.previous=max(arrival,self.previous or arrival)
            cold=self.proc is None; startup=0.;self.requests+=1;self.cold+=int(cold)
            ttl=self._ttl()
            try:
                if cold:startup=self._start()
                self.proc.stdin.write(json.dumps({"pixels":pixels},separators=(",",":"))+"\n");self.proc.stdin.flush()
                result=self._read()
                if "label" not in result:raise RuntimeError("worker failed")
                latency=(time.monotonic()-arrival)*1000
                self.latencies.append(latency);self.misses+=int(latency>self.slo_ms)
                row={"label":result["label"],"cold":cold,"queue_ms":(entered-arrival)*1000,
                     "startup_ms":startup,"compute_ms":result["compute_ms"],"latency_ms":latency,"ttl_s":ttl,
                     "policy":self.policy}
                self._event("prediction",**row);self._schedule(ttl)
                return row
            except BaseException:
                self.errors+=1;self._stop("request_error");raise
    def snapshot(self):
        with self.lock:
            active=self.active+(time.monotonic()-self.started if self.started is not None else 0.)
            return {"scope":"Local CPU child-process wall-clock uptime; price is a hypothetical rate, not billing.",
                    "policy":self.policy,"worker_running":self.proc is not None and self.proc.poll() is None,
                    "worker_pid":self.proc.pid if self.proc is not None else None,"elapsed_s":time.monotonic()-self.t0,
                    "next_idle_release_s":max(0,self.expiration-time.monotonic()) if self.expiration else None,
                    "active_s":active,"estimated_cost_usd":active/3600*self.rate,"assumed_rate_usd_per_hour":self.rate,
                    "requests":self.requests,"successes":len(self.latencies),"errors":self.errors,
                    "starts":self.starts,"stops":self.stops,"cold_requests":self.cold,
                    "p50_ms":quantile(self.latencies,.5),"p95_ms":quantile(self.latencies,.95),
                    "startup_p50_ms":quantile(self.startup_times,.5),"slo_ms":self.slo_ms,
                    "slo_misses":self.misses,"events":list(self.events)}
    def close(self):
        with self.lock:
            if not self.closed:
                self.closed=True;self._stop("controller_closed")
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
