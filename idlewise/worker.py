"""One isolated process; newline-delimited JSON through stdin/stdout."""
import argparse
import json
import sys
import time
from .model import load_model, predict, DEFAULT_MODEL

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--model",default=str(DEFAULT_MODEL))
    args=p.parse_args()
    model=load_model(args.model)
    print(json.dumps({"ready": True}),flush=True)
    for line in sys.stdin:
        try:
            msg=json.loads(line)
            t=time.perf_counter_ns()
            label=predict(model,msg["pixels"])
            print(json.dumps({"label":label,"compute_ms":(time.perf_counter_ns()-t)/1e6}),flush=True)
        except (ValueError,TypeError,KeyError,OverflowError):
            print(json.dumps({"error":"invalid input"}),flush=True)
if __name__=="__main__":main()
