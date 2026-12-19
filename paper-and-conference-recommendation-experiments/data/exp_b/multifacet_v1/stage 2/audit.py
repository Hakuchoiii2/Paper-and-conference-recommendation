import sys,json,csv
from pathlib import Path
import numpy as np
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
from data.exp_b.multifacet_v1.ranking import run as b
base=b.DEFAULT_DATASET
out=base/'results/stage2'
shared=b.ROOT/'data/shared_facets'
def rows(p):
 with p.open(encoding='utf8') as h:
  for l in h:yield json.loads(l)
def save(n,r):
 with (out/n).open('w',encoding='utf-8-sig',newline='') as h:
  w=csv.DictWriter(h,fieldnames=r[0]);w.writeheader();w.writerows(r)
models=['silver','Gemma9B','Llama8B','Qwen14B','Qwen4B','Qwen8B']
release=b.load_release(base/'releases/reviewed_20261214')
truth=release['truth_queries']
corpus=b.load_papers(base.parent/'data_preparation/input/papers.jsonl')
details=[];stats=[];flags={};cover={};log=[]
for m in models:
 p=shared/('validated_silver/validated_silver.jsonl' if m=='silver' else m+'/papers_facets.jsonl')
 flags[m]={r['paper_id'] for r in rows(p) if r.get('fallback_used')}
 papers={k:v.copy() for k,v in corpus.items()};b.load_facets(p,papers)
 cover[m]={f:{k for k,v in papers.items() if v[f]} for f in b.FACETS}
 for e in ['sentence-bert','specter2','tfidf']:
  if e=='tfidf':
   ids,vec,mask,_=b.encode_vectors(papers,e,b.DEFAULT_SBERT_MODEL,b.DEFAULT_SPECTER_ADAPTER,16)
   full={}; valid={f:{k for k,x in zip(ids,mask[f]) if x} for f in b.FACETS}
  else:
   valid=cover[m]
   full={r['query_id']:{t['paper_id']:t['score'] for t in r['ranking']} for r in rows(base/'results/exp_b_reviewed_20261214/run_001'/e/e/'test/bo1_full.jsonl')}
  for r in rows(out/e/(m+'.jsonl')):
   q=r['query_id'];f=r['target_facet'];p0=truth[q]['query_paper_id']
   if q not in full:
    v=vec['full'];full[q]=dict(zip(ids,(v@v[ids.index(p0):ids.index(p0)+1].T).toarray().ravel()))
   rel={x['paper_id']:x['relevance'][f] for x in truth[q]['candidates'] if x['relevance'][f]!=None}
   scores={x['paper_id']:x['score'] for x in r['ranking']}
   def calc(s):
    top=sorted(rel,key=lambda k:(-s[k],k))[:10]
    return b._dcg([rel[k] for k in top],10)/ideal
   ideal=b._dcg(sorted(rel.values(),reverse=True)[:10],10)
   y=r['metrics']['ndcg@10'];assert abs(calc(scores)-y)<1e-10
   ft=calc(full[q]);alt=ft if p0 in flags[m] else calc({**scores,**{k:full[q][k] for k in flags[m] if k in scores}})
   missing=f!='overall' and p0 not in valid[f]
   if f!='overall':
    assert abs(r['facet_fallback_rate']-(1 if missing else 1-(len(valid[f])-1)/4209))<1e-8
   details.append(dict(encoder=e,model=m,facet=f,query=p0,ndcg=y,full=ft,mask_flagged=alt,flag=int(p0 in flags[m]),missing=int(missing),fallback=r['facet_fallback_rate'],flag_top10=sum(x['paper_id'] in flags[m] for x in r['ranking'][:10])/10))
  print(m,e,flush=True)
save('query_audit.csv',details)
def summarize(details):
 groups=defaultdict(list)
 for r in details:groups[r['encoder'],r['model'],r['facet']].append(r)
 for (e,m,f),g in groups.items():
  ref={x['query']:x['ndcg'] for x in groups[e,'silver',f]}
  d=np.array([x['ndcg']-ref[x['query']] for x in g])
  lo,hi=np.percentile(np.random.default_rng(42).choice(d,(10000,len(g))).mean(1),[2.5,97.5])
  clean=[i for i,x in enumerate(g) if not any(next(z for z in groups[e,n,f] if z['query']==x['query'])['flag'] for n in models)]
  common=[i for i,x in enumerate(g) if not any(next(z for z in groups[e,n,f] if z['query']==x['query'])['missing'] for n in models)]
  avg=lambda k:np.mean([x[k] for x in g])
  miss=[i for i,x in enumerate(g) if x['missing']]
  stats.append(dict(encoder=e,model=m,facet=f,n=len(g),ndcg=avg('ndcg'),delta=d.mean(),low=lo,high=hi,wins=sum(d>1e-9),ties=sum(abs(d)<=1e-9),losses=sum(d< -1e-9),fallback_pct=100*avg('fallback'),missing=len(miss),flagged=sum(x['flag'] for x in g),flag_top10_pct=100*avg('flag_top10'),mask_delta=avg('mask_flagged')-avg('ndcg'),full=avg('full'),gain=avg('ndcg')-avg('full'),clean_n=len(clean),clean_delta=d[clean].mean(),common_n=len(common),common_delta=d[common].mean() if common else None,missing_part=d[miss].sum()/len(g),present_part=(d.sum()-d[miss].sum())/len(g),max_full_error=max([abs(g[i]['ndcg']-g[i]['full']) for i in miss] or [0])))
 save('facet_audit.csv',stats)
summarize(details)
L=['# Exp B Stage 2 · Phân tích theo khía cạnh và fallback','',
'35 bài mốc TEST, mỗi bài có 4.209 ứng viên. BF4 có 35 Problem, 35 Task, 34 Method, 28 Dataset và 34 Contribution. Macro là trung bình đều của năm điểm, nên Dataset vẫn chiếm 20%. BO4 có 35 truy vấn. Silver là nguồn đối chiếu, nhãn chấm điểm là relevance đã review.','',
'## Hai cơ chế khác nhau','',
'Cờ fallback_used là thuộc tính của bản ghi đầu ra trích xuất. Bản ghi có cờ vẫn có thể có văn bản. Fallback khi xếp hạng xảy ra nếu một trong hai phía không có biểu diễn facet dùng được. Khi đó BF4 dùng điểm title + abstract cho cả cặp. Nếu bài mốc thiếu facet, cả 4.209 cặp đều quay về điểm này. TF-IDF còn có thể mất văn bản không sinh token. Tỷ lệ cặp được đối chiếu với mask của encoder và log ranking cho từng truy vấn.','',
'|Nguồn|Cờ trên 4.210 bài|Cờ trên 35 mốc|Problem|Task|Method|Dataset|Contribution|','|---|---:|---:|---:|---:|---:|---:|---:|']
facets=['problem','task','method','dataset','contribution']
def get(e,m,f):return next(s for s in stats if (s['encoder'],s['model'],s['facet'])==(e,m,f))
for m,n in zip(models,['—',12,334,42,250,216]):
 g=[get('sentence-bert',m,f) for f in facets]
 L.append('|'+m+'|'+str(n)+'|'+(str(int(get('sentence-bert',m,'overall')['flagged'])) if m!='silver' else '—')+'|'+'|'.join(f"{s['fallback_pct']:.2f}% ({s['missing']})" for s in g)+'|')
L+=['','Mỗi ô facet ghi phần trăm cặp fallback của hai encoder dense, trong ngoặc là số mốc thiếu facet trên tập đủ điều kiện. Silver không có cờ tương đương.','',
'## Kết quả và kiểm tra độ nhạy','',
'Mỗi ô điểm ghi nDCG@10 và chênh lệch so với Silver. Dòng Full chỉ dùng title + abstract. Với TF-IDF, dòng Full dùng IDF của Silver, còn phép tính gain trong CSV dùng đúng IDF của từng nguồn.','',
'Bảng thứ hai đo thay đổi khi ép mọi cặp có ít nhất một bài gắn cờ fallback_used về điểm title + abstract, giữ nguyên tập ứng viên. Giá trị âm nghĩa là ép về văn bản gốc làm giảm điểm. Đây là can thiệp giả lập ở bước chấm điểm, không tái tạo đầu ra nếu lần trích xuất ban đầu thành công. Với encoder dense dùng điểm BO1 Stage 1 cùng checkpoint, với TF-IDF tính lại từ cùng corpus và facet của từng nguồn. Trên truy vấn BF4 hoàn toàn thiếu facet, nDCG@10 khớp điểm Full tới sai số dưới 1e-12.']
for e in ['sentence-bert','specter2','tfidf']:
 header=['|Nguồn|Problem|Task|Method|Dataset|Contribution|Macro BF4|BO4|','|---|---:|---:|---:|---:|---:|---:|---:|']
 L+=['','### '+e,'']+header
 for k in ['ndcg','mask_delta']:
  if k=='mask_delta':L+=['','Thay đổi sau khi ép cặp có cờ về điểm Full','']+header
  for m in (models+['Full'] if k=='ndcg' else models[1:]):
   g=[get(e,m if m!='Full' else 'silver',f) for f in facets+['overall']]
   a=[s['full' if m=='Full' else k] for s in g];a.insert(5,np.mean(a[:5]))
   if k=='ndcg' and m=='silver':ref=a
   L.append('|'+m+'|'+'|'.join((f'{v:+.4f}' if k!='ndcg' else f'{v:.4f}'+(f' ({v-u:+.4f})' if m not in ['silver','Full'] else '')) for v,u in zip(a,ref))+'|')
 L+=['','Phân rã chênh lệch với Silver. Hai cột đầu cộng lại bằng chênh lệch toàn tập. Mỗi nhóm dùng tổng chênh lệch chia cho số truy vấn toàn facet. Cột cuối chỉ giữ các bài mốc không có cờ ở cả năm LLM.','',
 '|Nguồn|Facet|Mốc thiếu|Mốc có|Δ trên mốc không cờ (n)|','|---|---|---:|---:|---:|']
 for m in models[1:]:
  for f in facets:
   s=get(e,m,f)
   L.append(f"|{m}|{f}|{s['missing_part']:+.4f}|{s['present_part']:+.4f}|{s['clean_delta']:+.4f} ({s['clean_n']})|")
L+=['','## Diễn giải theo từng facet','',
'**Dataset.** Silver có văn bản cho cả 28 mốc, còn LLM chỉ có 4–7. Chỉ 4 mốc có Dataset ở cả 6 nguồn. Trên Sentence-BERT, mức tăng trung bình của năm LLM so với Full chỉ 0,0018, so với 0,0306 của Silver. Gemma9B mất 0,0291 ở nhóm thiếu và bù 0,0010 ở nhóm có. Tác động này vẫn thấy khi loại mốc có cờ. Với TF-IDF, Silver tăng 0,1537 so với Full, còn LLM trung bình chỉ tăng 0,0334. Đây là nơi khác biệt về độ phủ thể hiện rõ nhất.','',
'Ví dụ P000558 chỉ mô tả ứng dụng Japanese Kana-Kanji conversion, không định danh bộ dữ liệu trong abstract. Silver ghi “Japanese Kana-Kanji conversion dataset”, cả năm LLM ghi NOT_MENTIONED. Sentence-BERT đạt 0,2942 với Silver và 0,1246 với cả năm LLM. Nhãn suy ra từ ngữ cảnh có thể giúp truy hồi mà không chứng minh tính chính xác của trích xuất. Cần kiểm tra thủ công nhiều trường hợp trước khi khái quát.','',
'**Problem.** Trên Sentence-BERT, phần giảm chủ yếu đến từ các mốc vẫn có văn bản. Với Llama8B, nhóm thiếu đóng góp −0,0047 và nhóm có −0,0278. Nhóm có vẫn gặp ứng viên trống. Tỷ lệ fallback thấp hơn các LLM khác không bảo đảm Llama8B xếp hạng tốt hơn. Cần kiểm tra cách diễn đạt vấn đề, độ cụ thể và lệch thang điểm giữa cosine facet và cosine Full.','',
'**Task.** Cả năm LLM vượt Silver với TF-IDF, Gemma9B tăng 0,0396. Với Sentence-BERT chỉ Gemma9B vượt Silver, còn SPECTER2 không nguồn nào vượt. Độ phủ cao giúp giữ tín hiệu, nhưng có thể từ khóa tác vụ hữu ích hơn với so khớp từ vựng. Chưa đo trực tiếp độ trùng từ.','',
'**Method.** Cả năm LLM tăng 0,0151–0,0208 so với Silver trên SPECTER2, dẫn đầu là Qwen4B. Lợi thế trung bình vẫn là +0,0209 khi loại mốc có cờ. Cùng nguồn trên TF-IDF đều thấp hơn Silver. Khả năng mã hóa tên kỹ thuật và biến thể diễn đạt là giả thuyết cần kiểm tra.','',
'**Contribution.** Qwen8B chỉ fallback 0,38% cặp nhưng Sentence-BERT vẫn thấp hơn Silver 0,0231. Cả năm LLM thấp hơn Silver với encoder này. Cần kiểm tra facet có giữ được kết quả, điều kiện và mức cải thiện hay chỉ tóm tắt mục tiêu. SPECTER2 cho thấy điểm cao hơn Silver vẫn có thể thấp hơn Full.','',
'## Lập luận cho bài báo','',
'BO4 và BF4 phản ứng khác nhau với độ phủ. Với Sentence-BERT, BO4 dành 90% cho Full và 4% cho Dataset. Khi Dataset thiếu, phần 4% này quay về Full. BO4 Silver đạt 0,6925, Full đạt 0,6975 và Qwen8B đạt 0,7022. Vì vậy chỉ khoảng 0,0048 là phần vượt Full. BF4 phụ thuộc trực tiếp vào facet được hỏi. Không nên diễn giải mức tăng BO4 như bằng chứng LLM trích xuất tốt hơn Silver. BO4 TF-IDF chỉ dùng Problem và Task, Dataset không có trọng số trực tiếp. BO4 SPECTER2 chỉ dùng Task, Dataset và Contribution.','',
'Đề xuất viết trong phần Discussion','',
'> Trên tập TEST, hiệu quả thay nguồn facet thay đổi theo khía cạnh và encoder. Với Sentence-BERT, cả năm nguồn LLM đạt điểm tổng thể cao hơn Silver nhưng điểm macro theo khía cạnh thấp hơn. Riêng Dataset, 21–24 trong 28 truy vấn dùng hoàn toàn độ tương đồng tiêu đề và tóm tắt. Phân rã theo truy vấn cho thấy phần lớn chênh lệch Dataset nằm ở nhóm này. Ngược lại, trên Problem, phần lớn chênh lệch xuất hiện khi bài mốc đã có mô tả. Kết quả gợi ý cần đánh giá đồng thời độ phủ, nội dung được trích xuất và cách tích hợp điểm khi thiếu thông tin.','',
'Giới hạn. Phân nhóm theo độ phủ là quan sát, độ khó truy vấn có thể khác nhau. Các khoảng bootstrap 95% trong facet_audit.csv lấy mẫu lại bài mốc theo cặp 10.000 lần, seed 42, chưa hiệu chỉnh đa so sánh. Không dùng thứ tự trên TEST để chọn cấu hình rồi coi đó là xác nhận độc lập. Qwen8B ghép hai lần chạy. Nên kiểm tra nhãn Dataset tường minh và suy diễn độc lập với relevance, thử cách xử lý thiếu trên DEV rồi đánh giá lại trên tập giữ riêng.','',
'## Dữ liệu đi kèm','',
'[Bảng theo facet](facet_audit.csv) có chênh lệch với Silver, khoảng bootstrap, thắng/hòa/thua, tỷ lệ cờ trong top 10, gain so với Full, thay đổi khi che bản ghi có cờ và nhóm mốc đủ facet ở mọi nguồn. [Bảng theo truy vấn](query_audit.csv) có tỷ lệ fallback dạng 0–1. Với BO4, fallback là trung bình trên năm facet kể cả facet trọng số 0, missing không áp dụng. Chạy lại bằng audit.py trong thư mục stage 2 với numpy và scikit-learn.']
(out/'Phan_tich_facet.md').write_text('\n'.join(L),encoding='utf8')

