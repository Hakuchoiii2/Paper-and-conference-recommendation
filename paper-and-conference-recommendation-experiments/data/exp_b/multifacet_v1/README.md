# Exp B · Xếp hạng bài báo

[Phân tích chương 5](results/Bao_cao_tong_hop_Exp_B.md) · [Stage 1](results/exp_b_reviewed_20261214/ExpB_20261214.csv) · [Stage 2](results/stage2/summary.csv) · [Độ nhạy](results/stage2/sensitivity/summary.csv)

## Dữ liệu của báo cáo

Release `reviewed_20261214` dùng 50 bài mốc × 4.209 ứng viên = 210.450 cặp. Mỗi cặp được chấm Overall và năm facet từ 0 đến 3. Loại nhãn null theo từng mục tiêu, giữ điểm 0. Bài mốc cần đủ thông tin và ít nhất một ứng viên có nhãn dương.

| Split | Bài mốc | Overall | Problem | Task | Method | Dataset | Contribution | Truy vấn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dev | 15 | 14 | 15 | 14 | 15 | 13 | 15 | 86 |
| Test | 35 | 35 | 35 | 35 | 34 | 28 | 34 | 201 |

Các CSV đã có trong Git. Để chạy lại, đặt `evaluation_queries.json`, `ground_truth.json`, `ideal_rankings_top100.json` vào `data/exp_b/multifacet_v1/releases/reviewed_20261214/`. Ba tệp này và đầu vào reviewer đầy đủ nằm ngoài Git. Nếu chỉ có `reviewed_pairs.json`, xem bước xuất release bên dưới. Thiếu cả hai nguồn thì chỉ có thể đọc kết quả đã lưu.

## Cài đặt môi trường

TF-IDF cần `numpy` và `scikit-learn`; Sentence-BERT cần `sentence-transformers`;
SPECTER2 cần `torch`, `transformers` và `adapters`. Cài các dependency còn thiếu
trong môi trường ranking trước khi chạy đủ ba representation. Checkpoint
Sentence-BERT mặc định là `sentence-transformers/all-mpnet-base-v2`; có thể khóa
checkpoint và revision qua CLI. Lần đầu chạy model pretrained cần truy cập được
model registry hoặc cache checkpoint tương ứng.

## Chạy Stage 1 và Stage 2

Từ thư mục experiments, dùng PowerShell. Kiểm tra dữ liệu trước khi tải encoder.

```powershell
$b = 'data/exp_b/multifacet_v1'
$release = "$b/releases/reviewed_20261214"
$inputsB = @('--dataset-dir', $release, '--papers', 'data/exp_b/data_preparation/input/papers.jsonl', '--facets', 'data/exp_b/data_preparation/output/validated_silver.jsonl')
python "$b/ranking/run.py" @inputsB --check-only
```

Kết quả mong đợi gồm 4.210 bài, 50 bài mốc, 210.450 cặp và 287 truy vấn. Mỗi encoder có một thư mục riêng. Stage 1 chọn trọng số BO3, BO4 và β của BF4 trên Dev rồi khóa trước Test. Stage 2 thay đồng thời nguồn facet của query và ứng viên, giữ nguyên cấu hình BO4 và BF4.

```powershell
$out = "results/exp_b/run_$(Get-Date -Format yyyyMMdd_HHmmss)"
foreach ($model in 'tfidf','sentence-bert','specter2') {
    python "$b/ranking/run.py" @inputsB --models $model --split all --output "$out/stage1/$model"
    if ($LASTEXITCODE) { throw "Stage 1 $model" }
    python "$b/stage 2/run.py" --model $model --dataset-dir $release --lock "$out/stage1/$model/locked_config.json" --output "$out/stage2" --extractors silver Gemma9B Llama8B Qwen14B Qwen4B Qwen8B
    if ($LASTEXITCODE) { throw "Stage 2 $model" }
}
```

Để kiểm tra riêng một encoder, chỉ giữ tên đó trong vòng lặp. [Chi tiết Stage 2](stage%202/README.md). Khi dùng lại lock gốc phải có đúng dữ liệu, mã băm và checkpoint. Lệnh trên tạo lock mới trong thư mục riêng.

## Cách đọc điểm

BO1 chỉ dùng title và abstract (Full), BO2 dùng năm facet đều nhau, BO3 dùng trọng số Dev, BO4 kết hợp Full với facet có trọng số. BF1 dùng Full, BF3 dùng facet đích, BF4 kết hợp cả hai. Khi một phía thiếu facet, dùng điểm Full. BF macro tính nDCG@10 trung bình trong từng facet rồi lấy trung bình đều năm facet. Các biến thể khác trong runner là phân tích bổ sung.

## Tùy chọn · Chuyển kết quả reviewer thành release

`export_reviewed.py` nhận `reviewed_pairs.json` theo contract trong
`docs/prompts/exp_b_v2_reviewer.md`. Script dùng Python standard library, không
cần encoder hay scikit-learn. Chạy từ thư mục gốc experiments:

```powershell
python .\data\exp_b\multifacet_v1\export_reviewed.py `
  --reviewed .\data\exp_b\ground_truth_generation_v2\reviewed\reviewed_pairs.json `
  --dataset-id exp_b_reviewed_20261214 --output ./data/exp_b/multifacet_v1/releases/reviewed_20261214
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
