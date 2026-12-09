# Exp-B Multifacet v1

Thư mục này chứa release dữ liệu và runner ranking theo thiết kế multifacet ngày 30/11. Đây là luồng **tách biệt** với Exp-B cũ ở `data/exp_b/ranking/`; không thay đổi schema, input, output hay cách chạy pipeline cũ.

## Cấu trúc

```text
data/exp_b/multifacet_v1/
  build/
    corpus_snapshot.jsonl
    anchors_and_splits.json
    candidate_universe.json
    pairs.jsonl
  annotation/
    judge_1.jsonl
    judge_2.jsonl
    reviewed_pairs.jsonl
    anchor_target_eligibility.json
  evaluation_queries.json
  ground_truth.json
  ideal_rankings_top100.json
  manifest.json
  quality_report.json
  ranking/
    run.py
  README.md
```

Ba file ở thư mục gốc (`evaluation_queries.json`, `ground_truth.json`,
`ideal_rankings_top100.json`) là input release cho ranking/evaluation. Các file
trong `build/` và `annotation/` là dữ liệu hỗ trợ dựng release, provenance và
resume annotation; runner không tạo hoặc sửa chúng. `manifest.json` và
`quality_report.json` do quy trình chuẩn bị dữ liệu cung cấp. Hiện runner kiểm
tra schema, tính nhất quán giữa ba file release và SHA-256 của ground truth trong
ideal rankings trước khi chạy.

Runner cũng đọc văn bản từ `build/corpus_snapshot.jsonl` nếu file này đã có;
nếu chưa có thì dùng corpus chuẩn `data/processed/papers.jsonl`. Mặc định
`F_ref` lấy từ `data/exp_a/generated/facets_silver.jsonl`. Nếu chọn snapshot hay
facet source khác, truyền rõ `--papers` và `--facets`. Mỗi record phải dùng
canonical `paper_id`; facets cần đủ năm key. Văn bản facet được ghép theo thứ tự
concept rồi evidence, loại bỏ đoạn trùng chính xác.

## Cài đặt môi trường

TF-IDF cần `numpy` và `scikit-learn`; Sentence-BERT cần `sentence-transformers`;
SPECTER2 cần `torch`, `transformers` và `adapters`. Cài các dependency còn thiếu
trong môi trường ranking trước khi chạy đủ ba representation. Checkpoint
Sentence-BERT mặc định là `sentence-transformers/all-mpnet-base-v2`; có thể khóa
checkpoint và revision qua CLI. Lần đầu chạy model pretrained cần truy cập được
model registry hoặc cache checkpoint tương ứng.

## Chạy

Chạy các lệnh sau từ thư mục gốc
`paper-and-conference-recommendation-experiments`:

```powershell
python .\data\exp_b\multifacet_v1\ranking\run.py --check-only
python .\data\exp_b\multifacet_v1\ranking\run.py --split dev
python .\data\exp_b\multifacet_v1\ranking\run.py --split test
```

`--check-only` xác thực input và báo số anchor/cặp/query, không tải encoder. DEV
chọn weights BO3/BO4 và beta BF4 chỉ bằng DEV, rồi lưu `locked_config.json`.
TEST yêu cầu config đã khóa và dừng nếu hash release, corpus, facets hoặc
checkpoint không khớp. `--split all` chạy DEV tuning trước rồi xuất cả DEV và
TEST; tùy chọn `--models tfidf`, `--models sentence-bert` hoặc
`--models specter2` để chạy riêng. Có thể đặt nguồn dữ liệu/model và thư mục kết quả:

```powershell
python .\data\exp_b\multifacet_v1\ranking\run.py --split dev `
  --papers .\data\exp_b\multifacet_v1\build\corpus_snapshot.jsonl `
  --facets .\data\exp_a\generated\facets_silver.jsonl `
  --sbert-model sentence-transformers/all-mpnet-base-v2 `
  --sbert-revision 0123456789abcdef `
  --output .\results\exp_b\multifacet_v1\exp_b_multifacet_release_001\run_001
```

Để retune trên DEV sau khi đổi input/checkpoint, thêm `--tune-on-dev`. Chạy lại
một split đã có ranking cần `--overwrite`; mặc định runner từ chối ghi đè.
Không tune theo test score.

## Đầu ra

Mặc định kết quả nằm tại
`results/exp_b/multifacet_v1/<dataset_id>/run_001/`. Mỗi representation có các
ranking BO/BF đầy đủ candidate universe và bản top 100 trong thư mục split
tương ứng. Các file cấp run lưu `locked_config`, per-query và aggregate metrics
theo split/target, paired bootstrap 2.000 lần (seed 42), latency, vector cache
theo input/model hash và run manifest.

Evaluator dùng gain `2^relevance - 1`, threshold binary `relevance >= 2`, và
mask riêng candidate có nhãn `null` theo target. Metrics gồm nDCG@5/10/20/100,
Precision/Recall/MAP@5/10/20/100, MRR@100 và judged coverage. TF-IDF dùng một
vocabulary/IDF chung cho whole text và năm facet trên snapshot (transductive);
Sentence-BERT và SPECTER2 dùng vector chuẩn hóa L2. Facet thiếu fallback sang
whole-text theo policy thiết kế; BF5 so facet query với whole-text candidate.
