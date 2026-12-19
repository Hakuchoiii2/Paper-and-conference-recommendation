"""Summarize across five extractors. Resample the same anchors at every weight."""
import csv
from pathlib import Path
import numpy as np
from sweep import OUT, GRID, stage, b

names = stage.EXTRACTORS
targets = ('overall',) + b.FACETS
summary, comparisons = [], []
report = ['# Exp B · Độ nhạy với trọng số Title + Abstract', '',
          'Mỗi ô ghi khoảng cách giữa điểm cao nhất và thấp nhất của 5 LLM, sau dấu / là điểm trung bình. BO4 dùng nDCG@10, BF4 lấy trung bình đều trên 5 facet. Gốc là cấu hình đã khóa trên DEV.', '',
          '| Encoder | Ranking | 0% | 25% | 50% | 75% | 100% | Gốc |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
errors = []
for model in stage.MODELS:
    data = {}
    for name in names:
        with (OUT/model/f'{name}.csv').open() as file:
            rows = list(csv.DictReader(file))
        assert len(rows) == 1206
        for row in rows:
            mode = row['mode']
            w = float(row['weight']) if mode == 'grid' else 'locked'
            if mode == 'locked':
                errors.append(float(row['locked_error']))
            data[name,w,row['query'],row['facet']] = float(row['ndcg'])
    ids = sorted({k[2] for k in data})
    assert len(ids)==35 and len(data)==6030
    draws = np.random.default_rng(42).multinomial(35, np.ones(35)/35, size=10000)
    tables = {'BO4': [], 'BF4': []}
    boot = {}
    for w in (*GRID, 'locked'):
        a = np.array([[[data.get((n,w,q,f), np.nan) for q in ids] for f in targets] for n in names])
        assert np.all(np.isfinite(a).sum(axis=2)==[35,35,35,34,28,34])
        mean = np.nanmean(a,axis=2)
        local = np.nanmean(np.ptp(a,axis=0),axis=1)
        resampled = (np.nan_to_num(a) @ draws.T) / (np.isfinite(a).astype(float) @ draws.T)
        for j, target in enumerate((*targets,'macro')):
            macro = target == 'macro'
            scores = mean[:,1:].mean(axis=1) if macro else mean[:,j]
            spread = np.ptp(scores)
            query_gap = local[1:].mean() if macro else local[j]
            summary.append(dict(encoder=model, target=target, weight=w, **dict(zip(names,scores)),
                                mean=scores.mean(), spread=spread, mean_query_spread=query_gap))
            if target in ('overall','macro'):
                label = 'BF4' if macro else 'BO4'
                tables[label].append(f'{spread:.4f} / {scores.mean():.4f}')
                boot[label,w] = np.ptp(resampled[:,1:].mean(axis=1) if macro else resampled[:,0],axis=0)
    for label, cells in tables.items():
        report.append('|'+model+'|'+label+'|'+'|'.join(cells)+'|')
        delta = boot[label,0.] - boot[label,.75]
        low,high = np.percentile(delta,[2.5,97.5])
        s=[x for x in summary if x['encoder']==model and x['target']==('macro' if label=='BF4' else 'overall')]
        comparisons.append(dict(encoder=model,method=label,spread_0_minus_75=s[0]['spread']-s[3]['spread'],
                                low=low,high=high,query_spread_0=s[0]['mean_query_spread'],
                                query_spread_75=s[3]['mean_query_spread']))
for filename,items in [('summary.csv',summary),('comparison.csv',comparisons)]:
    with (OUT/filename).open('w',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=items[0])
        writer.writeheader()
        writer.writerows(items)
report+=['','## So sánh 0% với 75%','',
         'Δ dương khi khoảng cách giữa 5 LLM nhỏ hơn ở 75%. Khoảng 95% mô tả biến thiên qua 10.000 mẫu bootstrap ghép cặp theo 35 bài mốc, seed 42, tính lại max và min trên từng mẫu. Hai cột cuối đo khoảng cách ngay trên từng truy vấn rồi lấy trung bình. Với BF4, tính trung bình theo từng facet trước khi lấy macro.','',
         '|Encoder|Phương pháp|Δ khoảng cách|Khoảng 95%|Theo truy vấn 0%|Theo truy vấn 75%|','|---|---|---:|---:|---:|---:|']
for x in comparisons:
    report.append('|{encoder}|{method}|{spread_0_minus_75:+.4f}|[{low:+.4f}, {high:+.4f}]|{query_spread_0:.4f}|{query_spread_75:.4f}|'.format(**x))
report+=['','## Kiểm tra và giới hạn','',
         f'Đối chiếu {len(errors)} điểm nDCG@10 ở trọng số gốc với Stage 2. Sai lệch tuyệt đối lớn nhất là {max(errors):.6g}.',
         '', 'Giữ nguyên trọng số tương đối của các facet BO4, chính sách fallback và nhãn TEST. BO4 dùng alpha, BF4 dùng beta. Trọng số gốc BO4/BF4 lần lượt là 90/80% với Sentence-BERT, 80/80% với SPECTER2 và 70/70% với TF-IDF.',
         '', '0% vẫn có fallback về Title + Abstract khi thiếu facet. 100% là đối chứng cơ học cho dense encoder. TF-IDF học IDF trên toàn bộ văn bản của từng nguồn nên điểm Full có thể khác nhau. So sánh 0% với 75% tránh dùng mốc 100% để lập luận về khả năng giảm độ nhạy.',
         '', 'Đây là phân tích khám phá trên TEST, không chọn lại trọng số. Khoảng bootstrap chưa hiệu chỉnh đa so sánh. Xem summary.csv để tra từng extractor, từng facet và từng mức.']
(OUT/'Report.md').write_text('\n'.join(report),encoding='utf8')

report += ['', '## Kết luận', '',
           'Từ 0% đến 75%, khoảng cách giảm trong cả 6 cấu hình. Bốn khoảng bootstrap của mức giảm nằm hoàn toàn trên 0, gồm cả hai phương pháp Sentence-BERT, TF-IDF BO4 và SPECTER2 BF4. SPECTER2 BO4 và TF-IDF BF4 có khoảng cách lớn nhất ở 50%. Vì vậy mức giảm không đồng đều giữa các encoder và phương pháp.',
           '', 'Với Sentence-BERT BF4 ở 75%, khoảng cách giữa các điểm macro là 0,0042 nhưng trung bình khoảng cách trên từng truy vấn là 0,0765. Điểm tổng hợp gần nhau vẫn có thể đi kèm khác biệt trên từng bài mốc. Phân tích này đo biến động nDCG, chưa đo độ trùng danh sách top 10.']
(OUT/'Report.md').write_text('\n'.join(report),encoding='utf8')
