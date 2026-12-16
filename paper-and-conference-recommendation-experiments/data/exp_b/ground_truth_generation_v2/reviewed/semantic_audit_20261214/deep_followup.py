from pathlib import Path

from collections import defaultdict
from math import log
import unicodedata
base=Path(__file__).resolve().parent
exec((base/"score_semantics.py").read_text(encoding="utf-8-sig").split('\nrows=read_jsonl',1)[0])
tok.no_truncation()
root=base/"deep_followup"
root.mkdir(exist_ok=True)
old={x["id"]:x for x in read_jsonl(base/"semantic_results.jsonl")}
todo=[r for r in read_jsonl(base/"evidence_units.jsonl") if old[r["id"]]["status"]=="needs_manual_review"]
with (base/"pair_links.csv").open(encoding="utf8",newline="") as f:
    links=[r for r in csv.DictReader(f) if old[r["evidence_id"]]["status"]=="needs_manual_review"]
assert len(todo)==4613 and len(links)==10319
def norm(t): return " ".join(unicodedata.normalize("NFKC",t).casefold().split())
def terms(t): return set(re.findall(r"[a-z0-9]{3,}",norm(t)))-set("this that the and from into using with were has have one our their which these paper study approach method results shows based than for are not".split())
def segments(text):
    pat=r'(?<=[.!?])\s+(?=[A-Z0-9(])|[\r\n]+|(?<=;)\s+'
    s=[a.strip() for a in re.split(pat,text) if a.strip()]
    yield from s
    yield from (' '.join(s[i:i+2]) for i in range(len(s)-1))
    # Long sentences broken into overlapping short clauses without changing text.
    for a in s:
        if len(a)>460:
            w=list(re.finditer(r"\S+",a))
            for i in range(0,len(w),32):
                yield a[w[i].start():w[min(i+51,len(w)-1)].end()]
counts=Counter()
texts={}
for r in todo:
    if r["source_paper_id"] not in texts:
        texts[r["source_paper_id"]]=list(r["contexts"])
    else:
        texts[r["source_paper_id"]]+=r["contexts"]
for ctxs in texts.values(): counts.update(set().union(*(terms(c["text"]) for c in ctxs)))
def weight(x): return 1+log((1+len(texts))/(1+counts[x]))
def numeric(t):
    f=unicodedata.normalize("NFKC",t)
    f=re.sub(r"(?<=\d),(?=\d{3}\b)","",f)
    f=re.sub(r"(?<=\d)\s+(?=%)","",f)
    return num(f)
def jobs_for(r):
    h=r["evidence"].strip()
    ht=terms(h)
    if not h or not ht: return [],"missing_evidence"
    if len(tok.encode(h,add_special_tokens=False).ids)>170: return [],"evidence_too_long_for_full_comparison"
    cand={}
    total=sum(map(weight,ht))
    for c in r["contexts"]:
        assert c["source"] and c["field"]
        for sp in segments(c["text"]):
            if norm(sp) in cand or len(sp)<28: continue
            common=ht & terms(sp)
            ov=sum(map(weight,common))/total
            if not common: continue
            cand[norm(sp)]=(ov,sp,c["source"],c["field"])
    chosen=[]
    for ov,sp,src,field in sorted(cand.values(),key=lambda x:(-x[0],len(x[1]))):
        if len(tok.encode(sp,add_special_tokens=False).ids)>180: continue
        if any(norm(sp) in norm(j[0]) and j[4]==ov for j in chosen): continue
        chosen.append((sp,h,src,field,ov))
        if len(chosen)==4: break
    return chosen,"no_matching_source_terms" if not chosen else None
def evaluate(rows):
    allj=[]; idx=[]
    for r in rows:
        j,why=jobs_for(r)
        idx.append((len(allj),len(allj)+len(j),why))
        allj+=j
    # Small batches bound CPU memory.
    probs=np.concatenate([score([(p,h) for p,h,*_ in allj[i:i+12]]) for i in range(0,len(allj),12)]) if allj else []
    for r,(a,b,why) in zip(rows,idx):
        o={"id":r["id"],"source_paper_id":r["source_paper_id"],"target":r["target"],"evidence":r["evidence"],"status":"still_unresolved"}
        if a==b:
            o["reason"]=why
            yield o
            continue
        def e(j): return float(probs[j][labels["entailment"]])
        def c(j): return float(probs[j][labels["contradiction"]])
        valid=[j for j in range(a,b) if not (numeric(allj[j][1])-numeric(allj[j][0]))]
        best=max(valid or list(range(a,b)),key=e)
        sp,h,s,f,ov=allj[best]
        competing=max((c(j) for j in range(a,b) if allj[j][4]>=max(.30,.9*ov)),default=0)
        missing=sorted(numeric(h)-numeric(sp))
        if e(best)>=.98 and not missing and ov>=.36 and competing<.45:
            o.update(status="semantic_support_candidate",reason="localized_source_span")
        elif missing:
            o["reason"]="numbers_not_matched"
        elif competing>=.90 and e(best)<.55:
            o.update(status="possible_conflict",reason="model_flags_possible_contradiction")
        else:
            o["reason"]="insufficient_support"
        assert any(sp in x["text"] or norm(sp) in norm(x["text"]) for x in r["contexts"]) or any(sp==w for x in r["contexts"] for w in segments(x["text"]))
        o.update(source=s,field=f,source_context=sp,entailment=round(e(best),6),contradiction_max=round(competing,6),weighted_coverage=round(ov,5),numbers_not_matched=missing)
        yield o

if "--pilot" in sys.argv:
    sample=todo[::97]
    started=time.monotonic()
    results=list(evaluate(sample))
    print(json.dumps({"pilot":len(results),"seconds":round(time.monotonic()-started,1),"counts":dict(Counter(x["status"] for x in results))}),flush=True)
    with (root/"pilot.jsonl").open("x",encoding="utf8") as f:
        for x in results: f.write(json.dumps(x,ensure_ascii=False)+"\n")
    raise SystemExit

out=root/"results.jsonl"
existing=read_jsonl(out) if out.exists() else []
seen={x["id"] for x in existing}
assert len(seen)==len(existing) and seen <= {r["id"] for r in todo}
remaining=[r for r in todo if r["id"] not in seen]
with out.open("a",encoding="utf8") as f:
    for i in range(0,len(remaining),64):
        for x in evaluate(remaining[i:i+64]):
            f.write(json.dumps(x,ensure_ascii=False)+"\n")
        f.flush()
        print(f"Checked {len(seen)+min(i+64,len(remaining))}/{len(todo)} unique evidence items",flush=True)
data=read_jsonl(out); ix={r["id"]:r for r in data}
assert len(data)==len(ix)==len(todo) and ix.keys()=={r["id"] for r in todo}
with (root/"pair_results.csv").open("x",encoding="utf-8-sig",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(links[0])+["status","reason","source","field","source_context"])
    w.writeheader()
    for r in links:
        x=ix[r["evidence_id"]]
        w.writerow({**r,**{k:x.get(k,"") for k in ["status","reason","source","field","source_context"]}})
summ={"automated_only":True,"unique_evidence_count":len(ix),"side_count":len(links),
      "distinct_pair_count":len({(r["query_id"],r["candidate_id"]) for r in links}),
      "unique_counts":dict(Counter(x["status"] for x in data)),
      "side_counts":dict(Counter(ix[r["evidence_id"]]["status"] for r in links)),
      "numeric_side_counts":dict(Counter(ix[r["evidence_id"]]["status"] for r in links if r["grade"]!="null")),
      "side_reasons":dict(Counter(ix[r["evidence_id"]]["reason"] for r in links))}
with (root/"summary.json").open("x",encoding="utf8") as f: json.dump(summ,f,indent=2)
print(json.dumps(summ),flush=True)


