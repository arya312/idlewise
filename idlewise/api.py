"""Loopback-only local demo API. Do not expose publicly without auth/rate limits."""
import argparse
import json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse
from .controller import Controller, POLICIES

class Handler(BaseHTTPRequestHandler):
    def respond(self,status,body):
        encoded=json.dumps(body,separators=(",",":")).encode()
        self.send_response(status);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(encoded)));self.end_headers();self.wfile.write(encoded)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/health":self.respond(200,{"ready":True})
        elif path=="/metrics":self.respond(200,self.server.controller.snapshot())
        else:self.respond(404,{"error":"not found"})
    def do_POST(self):
        if self.path!="/predict":self.respond(404,{"error":"not found"});return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=8192:raise ValueError("invalid size")
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict):raise ValueError("expected JSON object")
            self.respond(200,self.server.controller.infer(data.get("pixels")))
        except (ValueError,TypeError,OverflowError):self.respond(400,{"error":"invalid normalized 64-pixel input"})
        except (RuntimeError,TimeoutError,OSError):self.respond(503,{"error":"local worker unavailable"})
    def log_message(self,*args):pass

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--policy",choices=POLICIES,default="adaptive");p.add_argument("--ttl",type=float,default=1.)
    p.add_argument("--port",type=int,default=8000);p.add_argument("--host",default="127.0.0.1")
    a=p.parse_args()
    with Controller(policy=a.policy,fixed_ttl=a.ttl) as c, ThreadingHTTPServer((a.host,a.port),Handler) as s:
        s.controller=c
        print(f"IdleWise API listening on {a.host}:{s.server_port}",flush=True)
        try:s.serve_forever()
        except KeyboardInterrupt:pass
if __name__=="__main__":main()
