"""Optional remote comparison. Python 3.11+, authorized API key, explicit --run flag."""
import argparse, concurrent.futures, json, os, random, threading, time
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError, URLError
from study import design, episode, CASES, PILOT, BASE

MODEL="claude-opus-5-6"
RATE=(4,20)  # input and output per million standard tokens
LOCK=threading.Lock()
CANCEL=threading.Event()

class Direct(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--run",action="store_true")
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--limit",type=float,default=12)
    args=ap.parse_args()
    if not args.run or not (0<args.limit<=15):
        raise SystemExit("Set --run and choose a budget from $0 to $15")
    key=os.environ.get("ANTHROPIC_API_KEY","").strip()
    if not key:raise SystemExit("Set ANTHROPIC_API_KEY")
    args.out.mkdir(parents=True,exist_ok=True)
    meter=args.out/"meter.jsonl"
    account={"charged":0.0,"reserved":0.0,"n":0}
    if meter.exists():
        for line in meter.read_text().splitlines():
            account["charged"]+=json.loads(line)["usd"]
            account["n"]+=1
    def request(route,payload=None):
        req=Request("https://api.anthropic.com/v1/"+route,
                    data=json.dumps(payload).encode() if payload else None,
                    headers={"anthropic-version":"2023-06-01","x-api-key":key,"content-type":"application/json"})
        with build_opener(Direct()).open(req,timeout=90) as res:
            return json.load(res)
    try:
        available=[m["id"] for m in request("models?limit=100")["data"]]
    except HTTPError as e:
        raise SystemExit(f"Model listing returned HTTP {e.code}. No completion requested.")
    print("Available current models:",[m for m in available if m in [MODEL,"claude-sonnet-5-6"]],flush=True)
    if MODEL not in available:raise SystemExit("Pinned model unavailable")
    def infer(messages,options,seed):
        data=dict(model=MODEL,system=messages[0]["content"],messages=messages[1:],max_tokens=256,
                  output_config={"effort":"low","format":{"type":"json_schema","schema":{
                  "type":"object","properties":{"choice":{"type":"string","enum":list(options)}},
                  "required":["choice"],"additionalProperties":False}}})
        reserve=.035
        if len(json.dumps(data).encode())>3500: raise ValueError("Payload larger than design bound")
        for attempt in range(10):
            with LOCK:
                if CANCEL.is_set():raise RuntimeError("Stop requested")
                if account["charged"]+account["reserved"]+reserve>args.limit:raise RuntimeError("Stop at budget")
                account["reserved"]+=reserve
            try:
                body=request("messages",data)
            except HTTPError as e:
                if e.code in (429,529):
                    with LOCK: account["reserved"]-=reserve
                    delay=max(float(e.headers.get("retry-after",0)),min(65,3*2**attempt))
                    print("Backoff",e.code,delay,flush=True)
                    time.sleep(delay+random.random())
                    continue
                if e.code==400:
                    error=json.loads(e.read()).get("error",{}).get("message","")
                    print("Request rejected",error.replace(key,"[redacted]")[:250],flush=True)
                CANCEL.set()
                raise RuntimeError(f"HTTP {e.code}") from None
            except (URLError,TimeoutError):
                CANCEL.set()
                raise RuntimeError("Transport failure. Check billing before resuming.") from None
            usage={k:body["usage"].get(k,0) for k in ["input_tokens","output_tokens","cache_read_input_tokens","cache_creation_input_tokens"]}
            cost=(RATE[0]*(usage["input_tokens"]+usage["cache_read_input_tokens"]+2*usage["cache_creation_input_tokens"])+RATE[1]*usage["output_tokens"])/1e6
            with LOCK:
                account["reserved"]-=reserve
                account["charged"]+=cost
                account["n"]+=1
                with meter.open("a") as f:
                    f.write(json.dumps(dict(usd=cost,usage=usage,model=body["model"]))+"\n")
                if account["n"]%30==0: print(account["n"],"responses, estimated USD",round(account["charged"],4),flush=True)
            if body["model"]!=MODEL or body["stop_reason"]!="end_turn":
                CANCEL.set()
                raise RuntimeError(f"Unexpected model or stop: {body['model']} {body['stop_reason']}")
            raw=next(c["text"] for c in body["content"] if c["type"]=="text")
            return dict(output=json.loads(raw)["choice"],raw=raw,seed=None,choices=list(options),usage=usage)
        CANCEL.set()
        raise RuntimeError("Rate limit persisted")
    def run_cell(cell):
        task=PILOT if cell["case"]==PILOT[0] else next(x for x in CASES if x[0]==cell["case"])
        return dict(model=MODEL,cell=cell,**episode(task,cell,infer))
    plan=design()
    if json.loads((BASE/"results/plan.json").read_text())["cells"]!=plan:
        raise RuntimeError("Local plan differs")
    pilot=args.out/"pilot-frontier.jsonl"
    if not pilot.exists():
        row=run_cell(dict(plan[0],case=PILOT[0]))
        pilot.write_text(json.dumps(row)+"\n")
        print("Pilot complete",account["charged"],flush=True)
    target=args.out/(MODEL+".jsonl")
    done=[json.loads(x)["cell"] for x in target.read_text().splitlines()] if target.exists() else []
    if any(c not in plan for c in done):raise ValueError("Grid mismatch")
    with target.open("a",encoding="utf-8") as f,concurrent.futures.ThreadPoolExecutor(4) as pool:
        futures=[pool.submit(run_cell,c) for c in plan if c not in done]
        try:
            for job in concurrent.futures.as_completed(futures):
                f.write(json.dumps(job.result())+"\n");f.flush()
        except Exception:
            CANCEL.set()
            for job in futures:job.cancel()
            raise
    print("Complete",account,flush=True)

if __name__=="__main__":main()
