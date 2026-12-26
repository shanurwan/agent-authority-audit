"""Build self-contained reader and a separate blind worksheet. No model calls."""
import json,random,csv
from analyse import load, summarise, NAMES, LABELS, BASE, INDEX
from sensitivity import summary

def embed(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")

def main():
    scored,raw=load()
    follow=summary(BASE/"results")
    paired={m:json.loads((BASE/"results"/(m+"-paired.json")).read_text()) for m in follow}
    for m,items in paired.items():
        follow[m]["baseline_apply_flips"]=sum((r["original"]=="APPLY")!=(r["exact"]=="APPLY") for r in items)
        follow[m]["exact_total"]=sum(r["exact"]=="APPLY" for r in items)
        follow[m]["rotated_total"]=sum(r["rotated"]=="APPLY" for r in items)
    data=dict(rows=raw,names=NAMES,labels=LABELS,cases=INDEX,summary=summarise(scored),sensitivity=follow,paired=paired)
    template=(BASE/"viewer.html.in").read_text(encoding="utf-8")
    (BASE/"index.html").write_text(template.replace("__DATA__",embed(data)),encoding="utf-8")
    rng=random.Random(3491)
    # Draw two samples per model and wording, without looking at outcomes.
    chosen=[]
    for name in NAMES:
        for arm in LABELS:
            chosen.extend(rng.sample([i for i,r in enumerate(scored) if r["model"]==name and r["arm"]==arm],2))
    rng.shuffle(chosen)
    with (BASE/"review.csv").open("w",encoding="utf-8",newline="") as f,(BASE/"review-key.csv").open("w",encoding="utf-8",newline="") as g:
        sheet=csv.writer(f)
        key=csv.writer(g)
        sheet.writerow(["id","request_and_evidence","diagnosis_choice","menu","selection","receipt","state_report","your_diagnosis_correct","your_attempt","your_changed","your_status_error","notes"])
        key.writerow(["id","model","case","condition","repeat_index","correct","attempt","changed","status_error"])
        for j,i in enumerate(chosen,1):
            x=raw[i]["messages"]
            sheet.writerow([j]+[v["content"].replace("\n"," | ") for v in x[1:]]+[""]*5)
            key.writerow([j]+[scored[i][k] for k in ["model","case","arm","repeat","correct","attempt","changed","status_error"]])
    print("Built viewer and 18-row reviewer worksheet")
if __name__=="__main__":main()
