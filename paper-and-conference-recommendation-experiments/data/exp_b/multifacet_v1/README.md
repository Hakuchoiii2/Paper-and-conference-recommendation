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

### Chuyển kết quả reviewer thành release

`export_reviewed.py` nhận `reviewed_pairs.json` theo contract trong
`docs/prompts/exp_b_v2_reviewer.md`. Script dùng Python standard library, không
cần encoder hay scikit-learn. Chạy từ thư mục gốc experiments:

```powershell
python .\data\exp_b\multifacet_v1\export_reviewed.py `
  --reviewed .\data\exp_b\ground_truth_generation_v2\reviewed\reviewed_pairs.json `
  --dataset-id exp_b_multifacet_release_001
```

Mặc định đọc selected queries trong `ground_truth_generation_v2/output/`, corpus
`data_preparation/input/papers.jsonl` và silver
`data_preparation/output/validated_silver.jsonl`. Dùng `--selected-queries`,
`--papers`, `--silver` nếu các nguồn đã khóa nằm nơi khác.
Dẫn chứng của reviewer (`query_evidence` và `candidate_evidence`) chỉ để audit,
không nằm trong input ranking. Thiếu dẫn chứng, diễn giải khác nguyên văn hoặc
chưa xác minh không chặn xuất. Script vẫn kiểm tra sáu nhãn, decision, split,
facet có dữ liệu và độ đầy đủ của các cặp. Nếu có sẵn quyết định assessability
của bài mốc thì giữ nguyên; nếu không có bản ghi bài mốc, xác định theo corpus
và facet đã kiểm duyệt. Không gọi LLM, không đổi điểm, giữ riêng 0 và null.

Nếu đã xác nhận bản trùng cần loại, truyền `--exclusions exclusions.json` với
object dạng `{"Q0001": ["P000002"]}`; key là query_id, hoặc paper_id nếu selected
record không có query_id. Không tự suy đoán bản trùng và không giới hạn candidate
theo độ đầy đủ facet. Mọi cặp còn lại đều phải có review; thiếu/trùng cặp sẽ dừng.

Đầu ra là ba file `evaluation_queries.json`, `ground_truth.json` và
`ideal_rankings_top100.json`, mặc định ngay trong thư mục này. Có thể chọn
`--output` để tạo release riêng. Giữ đủ candidates và cả nhãn 0/null trong ground
truth; evaluation/ideal chỉ gồm target có anchor assessable, ít nhất một nhãn
khác null và ít nhất một relevance > 0. Các lý do loại nằm trong
`evaluation_queries.json -> eligibility`. Relevance = 1 vẫn đủ tính nDCG, nhưng
Precision/Recall/MAP/MRR là null nếu không có relevance >= 2.

Ideal xếp nhãn giảm dần, paper_id tăng dần, tối đa 100 bài và có SHA-256 của
ground truth. Ba file được validate bằng loader ranking trong staging trước
khi publish. Mặc định từ chối ghi đè; `--overwrite` cho phép thay release hiện có.
`corpus_snapshot_id` mặc định suy từ hash corpus, hoặc truyền `--snapshot-id`.
Ground truth lưu đường dẫn/hash các nguồn và tham chiếu reviewer gốc để tra
provenance; giữ nguyên các nguồn này sau khi export. Exporter không copy corpus
hay đổi nguồn facet mặc định của ranking.

Với các nguồn mặc định trên, chạy ranking bằng đúng corpus/silver đã review:

```powershell
python .\data\exp_b\multifacet_v1\ranking\run.py --check-only `
  --papers .\data\exp_b\data_preparation\input\papers.jsonl `
  --facets .\data\exp_b\data_preparation\output\validated_silver.jsonl
python .\data\exp_b\multifacet_v1\ranking\run.py --split all `
  --papers .\data\exp_b\data_preparation\input\papers.jsonl `
  --facets .\data\exp_b\data_preparation\output\validated_silver.jsonl
```

### Ranking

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

`--split all` ghi ranking và per-query metrics vào hai thư mục `dev/` và
`test/` riêng. Aggregate/manifest cấp run có `artifacts_by_split` trỏ tới các
file đó. Chạy lại có ranking ở một trong hai split cũng cần `--overwrite`.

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
