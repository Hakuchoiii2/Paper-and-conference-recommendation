
from collections import Counter
import csv, hashlib, json, os, re, sys, time
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

root=Path(__file__).resolve().parent
meta=json.loads((Path(os.environ["LOCALAPPDATA"])/"ExpB-Semantic-Audit-20261214/model_info.json").read_text())
cfg=json.loads(Path(meta["config"]).read_text())
labels={str(v).strip().lower():int(k) for k,v in cfg["id2label"].items()}
assert set(labels)=={"contradiction","entailment","neutral"},labels
tok=Tokenizer.from_file(meta["tokenizer"])
tok.enable_truncation(max_length=224,strategy="only_first")
tok.enable_padding()
opts=ort.SessionOptions()
opts.intra_op_num_threads=4
opts.inter_op_num_threads=1
sess=ort.InferenceSession(meta["model"],sess_options=opts,providers=["CPUExecutionProvider"])
inputs={i.name for i in sess.get_inputs()}
def score(pairs):
    encoded=tok.encode_batch(pairs)
    d={k:np.asarray(v,dtype=np.int64) for k,v in {
        "input_ids":[e.ids for e in encoded],"attention_mask":[e.attention_mask for e in encoded],
        "token_type_ids":[e.type_ids for e in encoded]}.items() if k in inputs}
    logits=sess.run(None,d)[0]
    logits=np.exp(logits-logits.max(axis=1,keepdims=True))
    return logits/logits.sum(axis=1,keepdims=True)
probe=score([
    ("The experiment used PostgreSQL and processed 500 records.","The researchers used PostgreSQL."),
    ("The study used PostgreSQL, not SQLite.","The study used SQLite."),
    ("A person is playing a guitar.","The person is wearing a red shirt."),
])
assert probe.argmax(axis=1).tolist()==[labels["entailment"],labels["contradiction"],labels["neutral"]],probe.tolist()
def words(t):
    return set(re.findall(r"\b[\w-]{3,}\b",t.casefold()))
def windows(text,hyp):
    if len(text)<=1050: return [text]
    sentences=re.split(r"(?<=[.?!])\s+(?=[A-Z])",text)
    if len(sentences)<2:
        return [text[:950],text[-950:]]
    hs=words(hyp)
    best=sorted(range(len(sentences)),key=lambda i:(-len(hs&words(sentences[i])),i))[:2]
    return list(dict.fromkeys(" ".join(sentences[max(i-1,0):i+2])[:1400] for i in best))
def num(t):
    return set(re.findall(r"(?<![\w.])\d+(?:[.,]\d+)*%?(?![\w.])",t))
def read_jsonl(p):
    with p.open(encoding="utf8") as f: return [json.loads(x) for x in f]
rows=read_jsonl(root/"evidence_units.jsonl")
def literal(r):
    return {"id":r["id"],"status":"literal_source_match",
            "locations":r["exact_source_locations"],"note":"Field may differ from original citation."}
def run(rset,writer):
    for start in range(0,len(rset),12):
        batch=rset[start:start+12]
        jobs=[]
        ranges=[]
        for r in batch:
            hy=r["evidence"]
            first=len(jobs)
            for ctx in r["contexts"]:
                if not hy.strip() or len(tok.encode(hy, add_special_tokens=False).ids) > 120:
                    continue
                for window in windows(ctx["text"],hy):
                    jobs.append((window,hy,ctx))
            ranges.append((first,len(jobs)))
        probs=score([(p,h[:1500]) for p,h,_ in jobs]) if jobs else []
        for r,(first,end) in zip(batch,ranges):
            if r["exact_source_locations"]:
                x=literal(r)
            elif first==end:
                x={"id":r["id"],"status":"needs_manual_review","reason":"missing_text"}
            else:
                best=max(range(first,end), key=lambda j:probs[j][labels["entailment"]])
                ev,hyp,ctx=jobs[best]
                e,c,n=(float(probs[best][labels[k]]) for k in ("entailment","contradiction","neutral"))
                missing=sorted(num(hyp)-num(ev))
                maxc=max(float(probs[j][labels["contradiction"]]) for j in range(first,end))
                if e>=.97 and maxc<.15 and not missing:
                    status="semantic_support_candidate"
                elif maxc>=.90 and e<.60:
                    status="possible_conflict"
                else:
                    status="needs_manual_review"
                x={"id":r["id"],"status":status,"entailment":round(e,6),"neutral":round(n,6),
                   "contradiction_max":round(maxc,6),"source":ctx["source"],"field":ctx["field"],
                   "source_context":ev,"numbers_not_matched":missing}
            writer.write(json.dumps(x,ensure_ascii=False)+"\n")
        writer.flush()

pending=[r for r in rows if not r["exact_source_locations"]]
if "--pilot" in sys.argv:
    with (root/"pilot_results.jsonl").open("x",encoding="utf8") as f:
        start=time.monotonic()
        run(pending[:72],f)
        print("PILOT",72,round(time.monotonic()-start,2),flush=True)
    raise SystemExit
out=root/"semantic_results.jsonl"
seen={x["id"] for x in read_jsonl(out)} if out.is_file() else set()
assert seen <= {r["id"] for r in rows}
todo=[r for r in pending if r["id"] not in seen]
with out.open("a",encoding="utf8") as f:
    for r in rows:
        if r["exact_source_locations"] and r["id"] not in seen:
            f.write(json.dumps(literal(r),ensure_ascii=False)+"\n")
    f.flush()
    total=len(todo)
    for start in range(0,total,96):
        run(todo[start:start+96],f)
        print(f"Scored {min(start+96,total)}/{total} new semantic evidence units",flush=True)
results=read_jsonl(out)
ids={r["id"]:r for r in results}
assert len(ids)==len(results)==len(rows) and set(ids)=={r["id"] for r in rows}
with (root/"pair_links.csv").open(encoding="utf8",newline="") as f: pairs=list(csv.DictReader(f))
assert len(pairs)==42202 and all(p["evidence_id"] in ids for p in pairs)
summary={"model":"cross-encoder/nli-deberta-v3-xsmall","revision":meta["revision"],
          "machine_triage_only":True,"evidence_units":len(ids),
          "unique_counts":dict(Counter(r["status"] for r in results)),
          "side_counts":dict(Counter(ids[p["evidence_id"]]["status"] for p in pairs)),
          "numeric_side_counts":dict(Counter(ids[p["evidence_id"]]["status"] for p in pairs if p["grade"]!="null"))}
with (root/"summary.json").open("x",encoding="utf8") as f: json.dump(summary,f,indent=2)
print(json.dumps(summary),flush=True)

