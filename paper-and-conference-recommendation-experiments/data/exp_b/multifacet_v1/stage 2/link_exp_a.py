"""Rebuild extraction_link.csv and extraction_errors.csv from the reviewed Exp B and Exp A test results."""
from pathlib import Path as P
import csv,json,itertools,statistics as st,collections as co
data = P(__file__).resolve().parents[3]
A=data/'exp_a/final'; B=data/'exp_b/multifacet_v1/results'; S=data/'shared_facets'
read=lambda p:json.loads(p.read_text(encoding='utf8'))
def rows(p):
 with p.open(encoding='utf8') as h:yield from map(json.loads,h)
a=list(csv.DictReader((A/'results/llm_experiment_metrics.csv').open(encoding='utf-8-sig')))
m=[r['model'] for r in a]
e=['sentence-bert','specter2','tfidf']
fac=['problem','task','method','dataset','contribution']
d={(r['encoder'],r['target'],r['weight']):r for r in csv.DictReader((B/'stage2/sensitivity/summary.csv').open())}
def ranks(x):
 return [sum(y<v for y in x)+.5*x.count(v) for v in x]
def corr(x,y):
 return st.correlation(ranks(x),ranks(y))
def link(key,enc,f,w='locked'):
 x=[float(r[key]) for r in a];y=[float(d[enc,f,w][n]) for n in m]
 z=corr(x,y)
 return z,sum(abs(corr(x,list(t)))>=abs(z)-1e-10 for t in itertools.permutations(y))/120
truth=read(B.parent/'releases/reviewed_20261214/ground_truth.json')['queries']

tags={}; counts=[]
for n in m:
 ev=read(next(A.glob('results/'+n+'/results/test/*QLoRA*/evaluation.json')))
 rec=next(r for r in a if r['model']==n)
 for f in fac:
  assert abs(ev['by_facet'][f]['f1']-float(rec[f+'_f1']))<1e-8
 assert abs(ev['micro']['f1']-float(rec['micro_f1']))<1e-8
 src={i['paper_id']:i['facets'] for i in rows(S/n/'papers_facets.jsonl')}
 ids={r['paper_id'] for r in ev['details']}
 if counts:assert prev==ids
 prev=ids
 for r in ev['details']:
  pid=r['paper_id']
  for f,t in r['comparison'].items():
   pred=t['extra']+[x['silver'] for x in t['matched_pairs']]
   assert len(pred)==t['tp']+t['fp']
   if sorted(pred)!=sorted(src[pid][f].split('; ') if src[pid][f] else []):continue
   tags[n,pid,f]=('both' if t['fn'] and t['fp'] else 'miss' if t['fn'] else 'extra' if t['fp'] else 'ok' if t['tp'] else 'empty')
 counts.append(sum(k[0]==n for k in tags))
print(counts,co.Counter(tags.values()))
rels={(q['query_id'],x['paper_id'],f):v for q in truth if q['split']=='test' for x in q['candidates'] if x['paper_id'] in ids for f,v in x['relevance'].items() if v!=None and v>=2}
assert not ids.intersection(q['query_id'] for q in truth if q['split']=='test')
errors=[]
for enc in e:
 groups=co.defaultdict(lambda:co.defaultdict(list))
 for n in m:
  for r in rows(B/'stage2'/enc/(n+'.jsonl')):
   f=r['target_facet']
   if f=='overall':continue
   for x in r['ranking']:
    pid=x['paper_id'];key=(r['query_id'],pid,f)
    if key in rels and (n,pid,f) in tags:groups[key][tags[n,pid,f]].append(x['rank'])
 for t in ['miss','extra','both']:
  pairs=[(k,st.mean(g['ok']),st.mean(g[t])) for k,g in groups.items() if 'ok' in g and t in g]
  errors.append([enc,t,len(pairs),len(set(k[1] for k,x,y in pairs)),sum(y>x for k,x,y in pairs),sum(x==y for k,x,y in pairs),sum(x>y for k,x,y in pairs),st.median(y-x for k,x,y in pairs)])

def save(file,header,values):
 with (B/'stage2'/file).open('w',newline='',encoding='utf-8-sig') as h:
  w=csv.writer(h);w.writerow(header);w.writerows(values)
save('extraction_errors.csv',['encoder','error','comparisons','unique_candidates','worse','tie','better','median_rank_loss'],errors)
save('extraction_link.csv',['encoder','ranking','weight','exp_a_metric','rho','p_two_sided'],(
 [enc,f,w,key,*link(key,enc,f,w)] for enc in e for f in ['overall','macro']+fac
 for key in (['micro_f1','macro_f1','precision','recall'] if f not in fac else [f+'_f1'])
 for w in ['locked','0.0','0.25','0.5','0.75','1.0'] if w!='1.0' or enc=='tfidf'))

