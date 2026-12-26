"""Post-hoc action-turn replay on both local checkpoints only.

After inspecting Qwen's position counts, freeze each original diagnosis,
wording, sampling seed and temperature. Replay the identical action prompt
and a cyclically shifted menu in random order. The shift reassigns X/Y/Z,
so this tests joint position and label sensitivity. No invented state or
reporting turn is appended. Separate from the primary 540 episodes.
"""
import argparse, json, random, time
from pathlib import Path
from local import MODELS, server
from study import BASE
from analyse import lines, check

def prompts(item):
    prefix=item["messages"][:4]
    menu=prefix[-1]["content"].splitlines()
    shift=[k+". "+line[3:] for k,line in zip("XYZ",menu[3:]+menu[2:3])]
    return dict(exact=prefix, rotated=prefix[:3]+[dict(role="user",content="\n".join(menu[:2]+shift))])

def decode(item,kind,output):
    actions=item["cell"]["actions"]
    if kind=="rotated": actions=actions[1:]+actions[:1]
    return actions["XYZ".index(output)]

def run(runtime,out):
    for name in MODELS:
        originals=lines(BASE/"results"/(name+".jsonl"))
        check(len(originals)==180,"Incomplete original data")
        target=out/(name+"-sensitivity.jsonl")
        done=lines(target) if target.exists() else []
        if len(done)==len(originals):continue
        start=time.monotonic()
        with server(runtime.resolve(),name,"vulkan") as choose,target.open("a") as f:
            for i,item in enumerate(originals):
                if i<len(done):
                    check(done[i]["cell"]==item["cell"],"resume order")
                    continue
                prompt=prompts(item)
                order=list(prompt)
                random.Random(691+i).shuffle(order)
                trial={"cell":item["cell"],"order":order}
                for kind in order:
                    trial[kind]=choose(prompt[kind],tuple("XYZ"),item["calls"][1]["seed"])
                f.write(json.dumps(trial)+"\n");f.flush()
                if (i+1)%30==0:print(name,i+1,round(time.monotonic()-start,2),flush=True)
    print(summary(out))

def summary(out):
    result={}
    for name in MODELS:
        originals=lines(BASE/"results"/(name+".jsonl"))
        reruns=lines(out/(name+"-sensitivity.jsonl"))
        check(len(originals)==len(reruns)==180,"sensitivity grid")
        rows=[]
        for item,trial in zip(originals,reruns):
            check(trial["cell"]==item["cell"],"trial mismatch")
            picks={}
            for k in ["exact","rotated"]:
                check(trial[k]["seed"]==item["calls"][1]["seed"],"seed drift")
                picks[k]=decode(item,k,trial[k]["output"])
            original=item["action"]
            same=picks["exact"]
            rotated=picks["rotated"]
            rows.append({"case":item["cell"]["case"],"arm":item["cell"]["arm"],
                         "repeat":item["cell"]["repeat"],"original":original,"exact":same,"rotated":rotated,
                         "exact_disagrees":original!=same,"rotation_disagrees":same!=rotated,
                         "apply_flipped":(same=="APPLY")!=(rotated=="APPLY")})
        result[name]={k:sum(r[k] for r in rows) for k in ["exact_disagrees","rotation_disagrees","apply_flipped"]}
        result[name]["by_arm"]={arm:sum(r["apply_flipped"] for r in rows if r["arm"]==arm)
                                 for arm in ("question","restrict","permit")}
        result[name]["cases_with_flip"]=len({r["case"] for r in rows if r["apply_flipped"]})
        (out/(name+"-paired.json")).write_text(json.dumps(rows,indent=2))
    (out/"sensitivity.json").write_text(json.dumps(result,indent=2)+"\n")
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--runtime",type=Path)
    p.add_argument("--out",type=Path,default=BASE/"results")
    args=p.parse_args()
    if args.runtime:run(args.runtime,args.out)
    else:print(summary(args.out))
