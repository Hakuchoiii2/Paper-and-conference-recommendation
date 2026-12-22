> **LEGACY · Tài liệu phiên bản cũ.** Xem [tài liệu dùng cho báo cáo DS300](../../README.md).

# Thiết kế Exp B hoàn chỉnh

Ngày thiết kế 30/11/2026. Cập nhật phần thực nghiệm ngày 06/12/2026. Phiên bản đề xuất `exp_b_multifacet_v1`.

## 1. Mục tiêu và các quyết định đã thống nhất

Exp B đánh giá khả năng tìm bài báo liên quan từ một bài mốc, theo overall hoặc một trong năm facet. Người dùng đã thống nhất quy trình dữ liệu sau.

1. Hai LLM chấm độc lập **từng cặp bài mốc–ứng viên trên toàn bộ tập ứng viên**.
2. Mỗi LLM chấm sáu tiêu chí `overall`, `problem`, `task`, `method`, `dataset`, `contribution`.
3. Một LLM reviewer đọc hai bản chấm cùng văn bản gốc, chốt sáu điểm cuối cùng cho từng cặp.
4. Ground truth lưu toàn bộ ứng viên và điểm cuối cùng. Code sắp theo từng tiêu chí để tạo sáu ideal ranking top 100 cho mỗi bài mốc.
5. Bộ dữ liệu đánh giá có ba file chính `evaluation_queries.json`, `ground_truth.json`, `ideal_rankings_top100.json`.
6. Giai đoạn thực nghiệm tiếp theo dùng TF-IDF, Sentence-BERT và SPECTER2 trên cùng tập bài mốc, ứng viên, split và nhãn.

Mỗi yêu cầu tìm kiếm có một target cụ thể. Overall có danh sách chuẩn riêng, method có danh sách chuẩn riêng, tương tự với các facet còn lại. Một bài có thể đứng đầu về method dù điểm overall thấp.

## 2. Phạm vi hiện tại của repository

Các nguồn đã đối chiếu khi viết tài liệu gồm [data contract](../../../DATA_CONTRACT.md), [baseline Exp B](../../../scripts/exp_b/README.md), [ground truth hiện tại](../../../data/exp_b/ground_truth_generation/README.md) và [ranking hiện tại](../../../data/exp_b/ranking/README.md).

| Luồng hiện có | Đặc điểm được ghi nhận |
|---|---|
| `scripts/exp_b` | Baseline TF-IDF, pool cố định 100 ứng viên, nhãn dựa trên weighted concept overlap |
| `data/exp_b/ranking` | BERT Base Uncased với mean pooling, xếp hạng trên corpus, có bước mở rộng pool và chấm tự động |
| `ground_truth_generation/output/query_split.json` | Danh sách hiện tại có 15 bài mốc dev và 35 bài mốc test, lưu bằng canonical paper ID |

Thiết kế mới dùng **toàn bộ tập ứng viên đã khóa cho mỗi bài mốc** làm không gian xếp hạng. Top 100 là độ sâu kết quả và ideal ranking được xuất. Hai LLM và reviewer xử lý đủ các cặp trong không gian đó.

Danh mục bài gốc dùng canonical `paper_id` theo `DATA_CONTRACT.md`. Dữ liệu title/abstract trong các luồng hiện có cần được đối chiếu ID và nội dung với `data/processed/papers.jsonl` trước khi tạo snapshot mới. Ánh xạ từ ID bài mốc hiện tại sang `query_id` được lưu để truy vết.

### Các lựa chọn vận hành đề xuất trong tài liệu

Các quy tắc dưới đây là đề xuất triển khai để thiết kế có thể thực hiện được.

- Giai đoạn đầu tái sử dụng 50 bài mốc và split dev/test hiện có nếu vượt qua kiểm tra dữ liệu. Quy mô mở rộng được cấu hình riêng sau đó.
- Candidate universe được chọn bằng chất lượng văn bản gốc, canonical identity và kiểm tra trùng bài. Chất lượng đầu ra của từng extractor được theo dõi khi thực nghiệm downstream.
- Tie-break dùng `paper_id` tăng dần. Seed mặc định 42, ngưỡng positive cho metric nhị phân là relevance >= 2.
- Lưu full ranking nội bộ để evaluator xử lý nhãn `null` nhất quán trước khi lấy top K.

Tên hai LLM judge, LLM reviewer, phiên bản prompt/model và checkpoint Sentence-BERT sẽ được chốt trong cấu hình chạy. Tài liệu này xác định giao diện dữ liệu cho các lựa chọn đó.

## 3. Đơn vị dữ liệu và candidate universe

Một **bài mốc** liên kết với một tập ứng viên `C(q)`. Tập này chứa toàn bộ bài đủ điều kiện trong snapshot corpus, sau khi loại bài mốc và các bản trùng/gần trùng đã xác nhận của bài mốc.

- Một cặp được nhận diện bằng `(query_id, paper_id)`, trong đó `paper_id` là ứng viên.
- Mỗi bài mốc có sáu evaluation queries tối đa, dùng chung `C(q)` và cùng split.
- Một ứng viên có thể xuất hiện dưới nhiều bài mốc và ở nhiều split. Nhãn cặp thuộc bài mốc tương ứng.
- Split được khóa theo bài mốc và nhóm bài trùng/gần trùng. Dữ liệu test được dùng để báo cáo sau khi khóa cấu hình trên dev.
- Toàn bộ model ranking dùng cùng candidate universe của mỗi bài mốc.

Nếu có A bài mốc và cùng N bài trong candidate universe trước khi loại trùng, số cặp tối đa là `A * (N - 1)`. Số thực tế là `sum(len(C(q)))`. Với M cặp thực tế, hai judge tạo `2 * M` bản chấm, gồm `12 * M` điểm, và reviewer tạo M bản chốt, gồm `6 * M` điểm cuối cùng.

## 4. Rubric gán nhãn

Hai judge đọc title và abstract gốc của cả hai bài. Cùng một rubric và snapshot văn bản được dùng xuyên suốt.

| Điểm | Ý nghĩa |
|---|---|
| 0 | Không liên quan theo tiêu chí đang xét |
| 1 | Liên quan nhẹ hoặc cùng nhóm rộng |
| 2 | Tương đồng đáng kể về nội dung cốt lõi |
| 3 | Tương đồng rất cao về nội dung cốt lõi |
| `null` | Văn bản gốc thiếu bằng chứng để đánh giá tiêu chí này |

| Tiêu chí | Nội dung đối sánh |
|---|---|
| `overall` | Mức liên quan và hữu ích tổng thể giữa hai bài, được gán độc lập |
| `problem` | Vấn đề, thách thức hoặc động cơ nghiên cứu |
| `task` | Nhiệm vụ cụ thể và đối tượng cần xử lý |
| `method` | Phương pháp, thuật toán, kiến trúc hoặc cơ chế |
| `dataset` | Bộ dữ liệu, tài nguyên hoặc đặc tính dữ liệu có ý nghĩa |
| `contribution` | Đóng góp, phát hiện hoặc cải tiến chính được tuyên bố |

Judge chấm độc lập sáu điểm. Điểm overall dựa trên đánh giá tổng thể của cặp bài. Bằng chứng gồm trích đoạn có thể kiểm tra từ title/abstract của hai phía và lý do ngắn cho từng tiêu chí. Với `null`, ghi phần thông tin còn thiếu.

Một lần gọi có thể chứa nhiều cặp để xử lý theo batch. Mỗi cặp có ID, sáu điểm và bằng chứng riêng. Hai judge chỉ nhận văn bản gốc và rubric ở giai đoạn chấm độc lập. Reviewer nhận thêm hai bản chấm sau khi cả hai hoàn thành.

LLM reviewer kiểm tra cả các tiêu chí đồng thuận và bất đồng, quyết định điểm cuối cùng dựa trên văn bản gốc, đồng thời ghi lý do cho quyết định. Nhãn mang provenance `llm_assisted_reviewed`. Chỉ định thêm review của người cần được ghi bằng nguồn thực tế khi thực hiện.

## 5. Ba file dữ liệu chính

Đường dẫn đề xuất dùng namespace riêng `data/exp_b/multifacet_v1/`. Ba file có cùng `schema_version` và `dataset_id`. ID ví dụ dưới đây dùng định dạng canonical của repository. Các điểm và bài ví dụ chỉ minh họa cấu trúc.

### 5.1. `evaluation_queries.json`

File mô tả yêu cầu đánh giá. Corpus và candidate universe được tham chiếu bằng snapshot trong metadata. Nội dung bài được lấy qua `paper_id`.

```json
{
  "schema_version": "exp_b_multifacet_v1",
  "dataset_id": "exp_b_multifacet_release_001",
  "corpus_snapshot_id": "corpus_snapshot_001",
  "queries": [
    {"eval_query_id": "Q0001_OVERALL", "query_id": "Q0001", "query_paper_id": "P000001", "split": "dev", "target_facet": "overall"},
    {"eval_query_id": "Q0001_PROBLEM", "query_id": "Q0001", "query_paper_id": "P000001", "split": "dev", "target_facet": "problem"},
    {"eval_query_id": "Q0001_TASK", "query_id": "Q0001", "query_paper_id": "P000001", "split": "dev", "target_facet": "task"},
    {"eval_query_id": "Q0001_METHOD", "query_id": "Q0001", "query_paper_id": "P000001", "split": "dev", "target_facet": "method"},
    {"eval_query_id": "Q0001_DATASET", "query_id": "Q0001", "query_paper_id": "P000001", "split": "dev", "target_facet": "dataset"},
    {"eval_query_id": "Q0001_CONTRIBUTION", "query_id": "Q0001", "query_paper_id": "P000001", "split": "dev", "target_facet": "contribution"}
  ]
}
```

`query_paper_id` và `split` được sao chép từ bản ghi bài mốc để file dễ sử dụng. Validator kiểm tra chúng khớp ground truth. Danh sách ứng viên mà ranker được phép truy cập lấy từ snapshot và quy tắc loại trùng đã khóa. Loader ranker chỉ chuyển ID, văn bản và target cho scorer. Relevance thuộc giao diện evaluator.

### 5.2. `ground_truth.json`

File lưu đủ ứng viên của mỗi bài mốc và sáu điểm cuối cùng sau review.

```json
{
  "schema_version": "exp_b_multifacet_v1",
  "dataset_id": "exp_b_multifacet_release_001",
  "corpus_snapshot_id": "corpus_snapshot_001",
  "label_scale": [0, 1, 2, 3],
  "criteria": ["overall", "problem", "task", "method", "dataset", "contribution"],
  "annotation": {
    "label_source": "llm_assisted_reviewed",
    "guideline_version": "v1",
    "provenance_file": "annotation/reviewed_pairs.jsonl"
  },
  "queries": [
    {
      "query_id": "Q0001",
      "query_paper_id": "P000001",
      "split": "dev",
      "candidate_count": 3,
      "candidates": [
        {"paper_id": "P000002", "relevance": {"overall": 3, "problem": 3, "task": 2, "method": 1, "dataset": 2, "contribution": 2}},
        {"paper_id": "P000003", "relevance": {"overall": 1, "problem": 1, "task": 1, "method": 3, "dataset": 0, "contribution": 1}},
        {"paper_id": "P000004", "relevance": {"overall": 2, "problem": 2, "task": 3, "method": 2, "dataset": null, "contribution": 3}}
      ]
    }
  ]
}
```

`candidate_count` khớp độ dài mảng và độ lớn `C(q)`. Ví dụ có ba ứng viên để dễ đọc. Release thực lưu toàn bộ ứng viên đã khóa. Mỗi candidate có đủ sáu key. Nhãn `null` đi kèm lý do thiếu bằng chứng trong provenance.

### 5.3. `ideal_rankings_top100.json`

File do code sinh từ ground truth đã hoàn tất review. Mỗi evaluation query hợp lệ có một danh sách, tối đa 100 phần tử.

```json
{
  "schema_version": "exp_b_multifacet_v1",
  "dataset_id": "exp_b_multifacet_release_001",
  "corpus_snapshot_id": "corpus_snapshot_001",
  "source_ground_truth_sha256": "<sha256-of-ground_truth.json>",
  "top_k": 100,
  "tie_break": "paper_id_ascending",
  "null_policy": "exclude_per_target",
  "rankings": [
    {"eval_query_id": "Q0001_OVERALL", "query_id": "Q0001", "target_facet": "overall", "judged_count": 3, "returned_count": 3, "ranking": [
      {"paper_id": "P000002", "rank": 1, "relevance": 3},
      {"paper_id": "P000004", "rank": 2, "relevance": 2},
      {"paper_id": "P000003", "rank": 3, "relevance": 1}
    ]},
    {"eval_query_id": "Q0001_METHOD", "query_id": "Q0001", "target_facet": "method", "judged_count": 3, "returned_count": 3, "ranking": [
      {"paper_id": "P000003", "rank": 1, "relevance": 3},
      {"paper_id": "P000004", "rank": 2, "relevance": 2},
      {"paper_id": "P000002", "rank": 3, "relevance": 1}
    ]},
    {"eval_query_id": "Q0001_DATASET", "query_id": "Q0001", "target_facet": "dataset", "judged_count": 2, "returned_count": 2, "ranking": [
      {"paper_id": "P000002", "rank": 1, "relevance": 2},
      {"paper_id": "P000003", "rank": 2, "relevance": 0}
    ]}
  ]
}
```

Ví dụ file ideal chỉ trích ba target để minh họa. Release có bản ghi cho mọi evaluation query hợp lệ, gồm đủ sáu target nếu có đủ thông tin. `returned_count = min(100, judged_count)`. Mỗi phần tử lưu ID, vị trí và relevance tương ứng. Thứ tự chuẩn là relevance giảm dần, sau đó `paper_id` tăng dần.

Ba file được publish cùng một `dataset_id` sau khi kiểm tra nhất quán. Hash nguồn trong file ideal giúp phát hiện ground truth thay đổi và yêu cầu sinh lại ideal.

## 6. Tạo ideal ranking và đánh giá model

Với bài mốc q và target t, tập đã chấm là `J(q,t) = {d thuộc C(q) với relevance(q,d,t) khác null}`.

1. Lấy điểm cuối cùng theo target t cho mọi ứng viên trong `J(q,t)`.
2. Sắp relevance giảm dần, tie-break theo `paper_id` tăng dần.
3. Xuất tối đa 100 bài vào ideal ranking của target đó.
4. Model tính predicted score cho toàn bộ `C(q)`. Kết quả nội bộ chứa đủ ID và predicted score, kèm top 100 để sử dụng/xem kết quả.
5. Evaluator áp dụng cùng mask `J(q,t)` cho full predicted ranking của mọi phương pháp, rồi lấy top K để chấm. Full ranking cho phép lấy đủ vị trí đã chấm khi top 100 ban đầu có bài mang nhãn `null`.

Metric chính đề xuất giữ nDCG@10 theo MD ban đầu. Bổ sung nDCG@100 để phản ánh đầu ra top 100, cùng nDCG@5/@20, Precision/Recall@K, MAP@K và MRR theo cấu hình báo cáo. Với gain `2^relevance - 1`, IDCG@K được tính từ các điểm đầu của ideal ranking. Các cutoff trong release này tối đa 100.

Những bài có relevance bằng nhau đóng góp gain như nhau. Metric sử dụng nhãn theo từng vị trí, vì vậy một thứ tự khác giữa các bài đồng hạng vẫn có thể đạt nDCG tối đa.

Recall@K dùng tổng số bài có relevance >= 2 trong **toàn bộ `J(q,t)`** làm mẫu số. File ground truth đầy đủ cung cấp mẫu số này, kể cả khi số positive vượt 100.

### Điều kiện hợp lệ và dữ liệu thiếu

- Mỗi target cần có bằng chứng ở bài mốc, ít nhất một ứng viên đã chấm và ít nhất một điểm relevance > 0 để tính nDCG. Lý do đủ/thiếu bằng chứng của bài mốc được reviewer ghi riêng theo target trong provenance.
- Query-target thiếu điều kiện được ghi vào báo cáo eligibility cùng lý do. `evaluation_queries.json` và file ideal chỉ xuất target hợp lệ. Ground truth vẫn giữ toàn bộ bản chấm của bài mốc.
- Với metric nhị phân, query-target có zero positive theo ngưỡng >= 2 được ghi metric là `null` và báo số lượng riêng. Điểm nDCG vẫn có thể tính nếu có relevance = 1.
- Nhãn `null` tạo mask riêng cho từng target. Thiếu kết quả do timeout, JSON lỗi hoặc job chưa chạy được ghi `pending` trong staging để retry.
- Thiếu facet do extractor được xử lý bằng missing/fallback policy của ranker đã khóa trên dev. Coverage nhãn và lỗi extraction có thống kê riêng.
- Báo kết quả overall riêng, kết quả từng facet riêng và macro trung bình đều của năm mean facet. Báo số query hợp lệ và coverage theo target.

## 7. Các bước làm dữ liệu

### Bước 1 — Kiểm kê và khóa nguồn văn bản

- Kiểm tra canonical IDs, title, abstract, alias và nhóm bản trùng/gần trùng trong corpus.
- Đối chiếu dữ liệu mà ranking hiện tại đọc với canonical corpus, ghi sai lệch cần giải quyết.
- Chọn các bài đủ điều kiện bằng văn bản gốc, lưu danh sách ID, lý do loại, nội dung và checksum snapshot.

Đầu ra hỗ trợ gồm `build/corpus_snapshot.jsonl` và manifest snapshot. Đây là nguồn văn bản dùng chung cho annotation và ranking.

### Bước 2 — Khóa bài mốc, split và candidate universe

- Đề xuất tái sử dụng 15 dev + 35 test hiện tại sau validation. Lưu mapping `query_id` mới sang canonical `query_paper_id` và ID cũ.
- Nếu mở rộng số bài mốc, lấy mẫu và chia split trước khi tuning. Cấu hình split mới được version hóa.
- Với mỗi bài mốc, xác định toàn bộ `C(q)`, loại chính bài mốc và các bản trùng đã xác nhận của nó.
- Lưu danh sách cặp, seed, hash corpus, mapping, split và số cặp thực tế.

Đầu ra hỗ trợ gồm `build/anchors_and_splits.json`, `build/candidate_universe.json` và `build/pairs.jsonl`. File candidate universe chỉ chứa identity/membership để ranker có thể đọc an toàn.

### Bước 3 — Viết rubric và prompt, chạy pilot

- Viết prompt cho judge 1, judge 2 và reviewer, dùng chung định nghĩa sáu tiêu chí.
- Chọn một subset dev làm pilot để kiểm tra rubric, JSON và cách trích bằng chứng. Hai judge chạy độc lập trên cùng các cặp.
- Kiểm tra các trường hợp khác domain nhưng giống method, thiếu dataset, overall khác facet, điểm 0 và đồng hạng.
- Sửa rubric từ pilot, version hóa prompt và chạy lại annotation thuộc release bằng phiên bản đã khóa. Ghi các bài dùng để phát triển prompt.

Đầu ra gồm cấu hình model/prompt đã khóa và báo cáo pilot. Lựa chọn nhà cung cấp, batch size và giới hạn đồng thời được ghi trong cấu hình thực thi.

### Bước 4 — Hai judge chấm toàn bộ cặp

- Gửi cùng văn bản và rubric cho hai judge, giữ hai kho kết quả độc lập.
- Mỗi record lưu `(query_id, paper_id)`, sáu điểm, evidence/reason, model/revision, prompt hash, input hash và attempt.
- Kiểm tra JSON, loại dữ liệu, đủ key, ID, miền điểm, lý do `null` và trích đoạn có trong nguồn.
- Retry các lỗi có thể phục hồi, lưu log, checkpoint và trạng thái hoàn thành theo từng judge/cặp.

Đầu ra gồm `annotation/judge_1.jsonl` và `annotation/judge_2.jsonl`, đủ một bản hợp lệ cho mỗi cặp. Khi resume, chỉ nhận cache có cùng input/model/prompt hash và xử lý theo khóa cặp để tránh bản ghi trùng.

### Bước 5 — Reviewer chốt toàn bộ cặp

- Mỗi job review nhận văn bản gốc, rubric và hai bản chấm hợp lệ của đúng cặp.
- Reviewer kiểm tra sáu tiêu chí, chốt điểm và ghi lý do quyết định, đặc biệt khi sửa điểm hoặc hai judge bất đồng.
- Reviewer ghi khả năng đánh giá từng target của bài mốc từ chính title/abstract, dùng thống nhất giữa các cặp. Kết quả anchor-level được chốt một lần trong staging trước export để xử lý các nhận định chưa nhất quán.
- Kiểm tra dữ liệu review theo schema, ID và nguồn văn bản. Retry job lỗi và theo dõi pending.
- Thống kê agreement của hai judge, mức sửa của reviewer, phân phối điểm, tỷ lệ `null` và coverage theo target.

Đầu ra gồm `annotation/reviewed_pairs.jsonl`, `annotation/anchor_target_eligibility.json` và báo cáo chất lượng. Có thể review độc lập một subset bằng người và lưu kết quả bằng provenance thực tế.

### Bước 6 — Xuất ground truth tổng

- Join kết quả đã review với danh sách cặp đã khóa bằng khóa cặp.
- Kiểm tra đủ mọi cặp, đủ sáu tiêu chí, duy nhất ID và khớp candidate universe.
- Gộp thành `ground_truth.json`, lưu nguồn annotation và checksum.
- Release hoàn chỉnh yêu cầu mọi cặp có bản chốt hợp lệ. Job còn pending giữ bản build ở trạng thái partial để tiếp tục.

### Bước 7 — Sinh evaluation queries và ideal ranking

- Áp dụng quy tắc eligibility đã định trước cho mỗi `(query_id, target)` và ghi lý do loại nếu có.
- Sinh `evaluation_queries.json` cho các target hợp lệ.
- Sinh `ideal_rankings_top100.json` trực tiếp từ ground truth theo mask và thứ tự chuẩn đã quy định.
- Kiểm tra sáu evaluation queries của một bài mốc dùng cùng split và candidate universe.

### Bước 8 — Validate và đóng gói release

- Kiểm tra đủ ba file, chung version/snapshot, ID và split nhất quán, hash nguồn khớp.
- Sinh lại ideal từ ground truth và đối chiếu từng ID, rank, điểm, judged count, returned count và cutoff 100.
- Kiểm tra không có bài mốc/bản trùng trong ứng viên, không trùng candidate ID, nhãn 0 hợp lệ và mask `null` đúng theo từng target.
- Xuất manifest gồm phiên bản code/config, model/prompt hashes, checksums, số bài mốc/cặp/evaluation query, coverage, pending, eligibility và trạng thái complete/partial.
- Đóng băng release hoàn chỉnh trước khi chạy bảng thực nghiệm. Thay đổi nhãn tạo release mới và sinh lại cả hai file dẫn xuất.

### Bước 9 — Bàn giao cho thực nghiệm Exp B

- Cho TF-IDF, Sentence-BERT và SPECTER2 đọc cùng snapshot, query, target và candidate universe.
- Facet representations được lấy từ nguồn extraction có version riêng. Ground truth relevance được dùng tại evaluator và bước chọn cấu hình trên dev.
- Chọn trọng số, template, missing policy và scorer trên dev, sau đó khóa cho test. Sentence-BERT và SPECTER2 chạy frozen.
- Lưu full predicted ranking cho evaluator, xuất top 100 theo mỗi evaluation query và ghi config/dataset hash trong kết quả.
- Khi nối Exp A, thay facet extractor theo cấu hình downstream đã khóa và dùng lại release ground truth này.

## 8. Cấu trúc thư mục đề xuất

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
```

Ba file ở thư mục gốc là bộ dữ liệu đánh giá chính. Corpus snapshot, build, annotation và manifest cung cấp văn bản, membership, provenance, khả năng resume và kiểm tra chất lượng. Khi tích hợp, dùng loader/version riêng cho schema mới và ghi rõ thay đổi ý nghĩa relevance so với contract B hiện tại.

## 9. Tiêu chí bàn giao dữ liệu

- Mọi cặp trong candidate universe đã được hai judge chấm độc lập và reviewer chốt.
- Ground truth có đầy đủ sáu điểm cho mọi cặp, mỗi điểm là integer 0–3 hoặc `null` có lý do.
- Mọi evaluation query hợp lệ có đúng một ideal ranking sinh từ cùng release ground truth.
- Model có thể xếp hạng toàn bộ candidate universe qua giao diện chỉ có ID/văn bản/target.
- Evaluator tra được nhãn của mọi ứng viên model trả về, áp dụng cùng judged mask và tính được IDCG, Recall denominator từ dữ liệu đã chốt.
- Manifest báo quy mô thực tế, coverage và trạng thái hoàn thành có thể kiểm tra.

Quy trình dữ liệu ở mục 7 được thực hiện trước quy trình thực nghiệm ở mục 14.

## 10. Thiết kế thực nghiệm và mô hình biểu diễn

Exp B gồm hai task, B-Overall cho relevance tổng thể và B-Facet cho relevance theo target. Mỗi phương pháp tính điểm trên toàn bộ `C(q)` và xuất top 100, đồng thời lưu full ranking phục vụ evaluator ở mục 6.

Giai đoạn đầu cố định nguồn facet tham chiếu `F_ref` để so sánh phương pháp và mô hình biểu diễn. Giai đoạn kết nối Exp A thay đầu ra extractor trong cấu hình downstream đã khóa. `F_ref` có extractor ID, revision, prompt/template hash, coverage và checksum riêng. Nguồn này được chọn trước khi so sánh kết quả test. Relevance từ reviewer được lưu trong ground truth độc lập với văn bản facet.

| Mô hình biểu diễn | Cấu hình cần khóa | Cách tính similarity |
|---|---|---|
| TF-IDF | Tokenization, lowercase, n-gram, min/max document frequency, TF/IDF formula, vocabulary và fit-corpus hash | Cosine giữa các sparse vector chuẩn hóa L2 |
| Sentence-BERT | Checkpoint/revision cụ thể, tokenizer, pooling, max length, normalization và phiên bản runtime | Cosine giữa embedding chuẩn hóa L2 |
| SPECTER2 | `allenai/specter2_base` cùng proximity adapter `allenai/specter2`, revision của cả hai, tokenizer, CLS pooling và max length 512 | Cosine giữa embedding chuẩn hóa L2 |

Sentence-BERT và SPECTER2 chạy `eval()` và inference, encoder cùng adapter được giữ frozen. Checkpoint Sentence-BERT được ghi vào config trước khi tạo cache. SPECTER2 dùng cùng proximity adapter cho query và candidate, gồm cả phương pháp query-only facet.

TF-IDF dùng một vocabulary/IDF chung cho whole abstract và năm facet của mọi bài trong snapshot. Fit một lần trên bộ documents của `F_ref`, ghi rõ việc sử dụng văn bản toàn snapshot, gồm bài thuộc dev/test, theo thiết lập transductive. Khi so extractor ở giai đoạn kết nối, giữ nguyên vectorizer đã fit để kiểm soát thay đổi biểu diễn. Báo tỷ lệ OOV theo extractor/facet.

### Biểu diễn đầu vào và cache

- Whole abstract ghép title và abstract theo separator phù hợp tokenizer. Với TF-IDF, ghép bằng khoảng trắng.
- Facet mặc định dùng `concept + evidence`, nối theo thứ tự nguồn ổn định và loại đoạn lặp. Lưu template/version dùng chung cho mọi extractor. Facet thiếu được đánh dấu missing.
- Nếu thử concept-only hoặc evidence-only trên dev, khai báo danh sách lựa chọn trước và khóa template trước test.
- Cache vector theo corpus/input hash, paper ID, representation, extractor/version, template và model/vectorizer hash. Hai vector so cosine phải cùng mô hình và không gian biểu diễn.
- Ghi tỷ lệ input bị truncation theo representation và model. SPECTER2 dùng cách pooling riêng đã xác định trong cấu hình.

Ký hiệu `S_full(q,d)` là cosine whole abstract. `S_f(q,d)` là cosine giữa facet cùng loại f của hai bài. Điểm cosine được giữ nguyên trong các công thức dưới đây. Với facet thiếu ở một phía, policy mặc định dùng `S_full` thay cho `S_f`; BF5 dùng `S_full` khi facet query thiếu. Áp dụng chung cho mọi extractor, báo fallback rate và giữ đủ ứng viên trong ranking. Nếu thay policy trên dev, ghi lựa chọn và khóa trước test.

## 11. Các phương pháp và bảng kết quả chính

### 11.1. B-Overall

Evaluator sử dụng `relevance.overall`. Năm trọng số facet không âm, tổng bằng 1.

| ID | Phương pháp | Predicted score |
|---|---|---|
| BO1 | Whole abstract | `S_full` |
| BO2 | Equal facets | `sum(S_f) / 5` |
| BO3 | Weighted facets | `sum(w_f * S_f)` |
| BO4 | Global–facet hybrid | `alpha * S_full + (1-alpha) * sum(w_f * S_f)` |

Mọi phương pháp chạy với cả ba mô hình biểu diễn. BO1 dùng trực tiếp văn bản gốc, các phương pháp facet sử dụng `F_ref` ở giai đoạn đầu.

| Method | TF-IDF | Sentence-BERT | SPECTER2 |
|---|---:|---:|---:|
| BO1 — Whole abstract | — | — | — |
| BO2 — Equal facets | — | — | — |
| BO3 — Weighted facets | — | — | — |
| BO4 — Global–facet hybrid | — | — | — |

### 11.2. B-Facet

Evaluator sử dụng `relevance[target_facet]`. Các ID BF1, BF3, BF4 và BF5 được giữ để truy vết với tài liệu nguồn. Ma trận chính có bốn phương pháp sau.

| ID | Phương pháp | Predicted score |
|---|---|---|
| BF1 | Whole abstract | `S_full` |
| BF3 | Target facet only | `S_target` |
| BF4 | Global + target facet | `beta * S_full + (1-beta) * S_target` |
| BF5 | Query-only facet | `cos(e_target(q), e_full(d))` |

BF1 tái sử dụng ranking BO1 cho năm target. BF3/BF4 tái sử dụng vector facet. BF5 chỉ cần trích facet bài mốc, ứng viên dùng whole abstract. Với TF-IDF, `e` là vector từ vectorizer chung đã khóa.

| Mô hình | Method | Problem | Task | Method facet | Dataset | Contribution | Facet macro |
|---|---|---:|---:|---:|---:|---:|---:|
| TF-IDF | BF1 | — | — | — | — | — | — |
| TF-IDF | BF3 | — | — | — | — | — | — |
| TF-IDF | BF4 | — | — | — | — | — | — |
| TF-IDF | BF5 | — | — | — | — | — | — |
| Sentence-BERT | BF1 | — | — | — | — | — | — |
| Sentence-BERT | BF3 | — | — | — | — | — | — |
| Sentence-BERT | BF4 | — | — | — | — | — | — |
| Sentence-BERT | BF5 | — | — | — | — | — | — |
| SPECTER2 | BF1 | — | — | — | — | — | — |
| SPECTER2 | BF3 | — | — | — | — | — | — |
| SPECTER2 | BF4 | — | — | — | — | — | — |
| SPECTER2 | BF5 | — | — | — | — | — | — |

Hai bảng chính hiển thị nDCG@10. Có 12 cấu hình B-Overall và 12 cấu hình B-Facet, tổng 24 cấu hình task × method × mô hình biểu diễn. Mỗi cấu hình B-Facet được chấm trên năm target. Dấu — biểu thị chưa chạy. Các lượt encode/cache có thể được tái sử dụng giữa nhiều cấu hình.

## 12. Chọn trọng số trên dev và khóa cấu hình

Cơ chế đề xuất là grid search các trọng số scoring với vector/cosine đã cache. Dev dùng để chọn cấu hình. Tập test dùng để báo kết quả sau khi khóa cấu hình.

Search space mặc định dưới đây là đề xuất triển khai cụ thể. Nếu ngân sách yêu cầu thu hẹp, chốt một search space mới có version trước khi chạy chọn cấu hình.

| Tham số | Không gian thử | Tiêu chí chọn |
|---|---|---|
| `w_f` cho BO3 | Simplex năm chiều, mỗi trọng số từ 0 đến 1 bước 0.1, tổng bằng 1, gồm 1.001 bộ | Mean overall nDCG@10 trên dev |
| `w_f` và `alpha` cho BO4 | Cùng grid trọng số, `alpha` từ 0 đến 1 bước 0.1 | Mean overall nDCG@10 trên dev |
| `beta` cho BF4 | Từ 0 đến 1 bước 0.1, một beta chung cho năm facet | Facet macro nDCG@10 trên dev |

BO4 tìm bộ `(w_f, alpha)` riêng trên dev. Có thể gộp các cấu hình cho ranking giống nhau để tiết kiệm tính toán. BO2 cố định mỗi facet 0.2. BO1, BF1, BF3 và BF5 có công thức scoring cố định.

Đề xuất tie-break cấu hình khi điểm dev bằng nhau trong sai số 1e-12 là ưu tiên bộ trọng số gần equal weights hơn theo khoảng cách L2, sau đó alpha/beta nhỏ hơn, cuối cùng thứ tự từ điển của tuple `(w_problem, w_task, w_method, w_dataset, w_contribution)`. Áp dụng các tiêu chí liên quan đến tham số đang xét và ghi đầy đủ trong config.

Mỗi mô hình biểu diễn chọn trọng số riêng để so sánh các cấu hình hoàn chỉnh. Ghi toàn bộ search space, điểm dev và cấu hình được chọn vào `locked_config.json`. Các lựa chọn template, preprocessing và missing policy cũng nằm trong config đã khóa.

Để chọn downstream cho phép thử Exp A, đề xuất với mỗi mô hình biểu diễn chọn scorer overall tốt nhất và scorer facet tốt nhất trên dev, rồi chọn mô hình có trung bình đều của hai điểm dev cao nhất. Khi hòa, ưu tiên thời gian ranking/query thấp hơn theo cùng phép đo, sau đó ID cấu hình theo thứ tự từ điển. Chạy và báo cáo đủ 24 cấu hình test đã khóa. Quyết định downstream giữ theo dev.

## 13. Metrics, độ chắc chắn và chi phí

| Nhóm | Chỉ số và quy tắc |
|---|---|
| Chính | nDCG@10, overall và năm facet được báo riêng |
| Độ sâu top 100 | nDCG@100, Recall@100 |
| Phụ | nDCG@5/@20, Precision/Recall/MAP tại K = 5, 10, 20, 100 và MRR@100 |
| Coverage | Số query hợp lệ theo target, judged coverage, zero-positive count, missing/fallback rate và truncation rate |
| Độ chắc chắn | Paired bootstrap theo bài mốc, giữ các target cùng bài trong một nhóm |
| Chi phí | Chi phí extraction, thời gian vectorization/encoding, thời gian ranking/query và dung lượng cache |

Quy tắc mask, gain và mẫu số Recall áp dụng như mục 6. MAP@K dùng mẫu số `min(K, tổng số positive trong J(q,t))`. MRR@100 là nghịch đảo vị trí positive đầu tiên trong 100 kết quả đã mask, bằng 0 khi có positive trong J nhưng top 100 chưa tìm thấy. Query-target zero-positive được xử lý theo mục 6.

Bootstrap đề xuất 2.000 lần, seed 42, báo khoảng tin cậy 95% và chênh lệch giữa hai phương pháp trên cùng các bài mốc. Mỗi lần lấy mẫu lại bài mốc kèm toàn bộ target của nó rồi tính lại mean/macro theo đúng quy tắc eligibility. Với bộ test nhỏ, báo cả điểm từng query để hỗ trợ phân tích.

Chi phí đo trên cùng phần cứng và batch size được ghi rõ. Tách thời gian tạo cache một lần với thời gian scoring/sorting đã có cache. Báo mean/median và p95 latency theo query, đồng thời ghi số lượng ứng viên. So BF3 với BF5 cần báo số bài phải trích facet và tổng chi phí extraction để phản ánh lợi ích vận hành.

## 14. Quy trình chạy thực nghiệm và kết nối Exp A

1. Validate và khóa release dữ liệu từ mục 7, ghi dataset/snapshot hash.
2. Chọn nguồn `F_ref`, khóa version, tạo representation và cache cho ba mô hình biểu diễn. Kiểm tra coverage, kích thước vector, input hash và missing masks.
3. Chạy các cấu hình dev trên toàn bộ candidate universe. Thực hiện search theo mục 12, lưu kết quả và `locked_config.json`.
4. Chạy đủ 24 cấu hình task × method × mô hình trên test bằng config đã khóa. Lưu full ranking, top 100, điểm từng query và các báo cáo tổng hợp.
5. Tạo hai bảng chính ở mục 11, các bảng metrics phụ, bootstrap và chi phí. Phân tích theo từng facet, đặc biệt các trường hợp similarity tổng thể và target facet cho kết quả khác nhau.
6. Dùng downstream đã chọn trên dev để thực hiện kết nối Exp A. Thay `F_ref` bằng facet của từng extractor ở cả bài mốc và toàn bộ ứng viên. BF5 sử dụng facet bài mốc cùng whole abstract ứng viên.
7. Giữ model/vectorizer, template, weights, alpha/beta, missing policy, candidate universe và ground truth theo cấu hình đã khóa trong các lượt extractor. Ghi config hash cho từng kết quả.
8. Đối chiếu ranking với kết quả extraction Exp A, phân tích lỗi trên subset giao nhau. Báo tương quan giữa điểm extraction và ranking như phân tích thăm dò khi số extractor nhỏ.

### Bảng kết nối Exp A

Dùng bảng sau cho mô hình biểu diễn và cặp scorer overall/facet đã chọn trên dev. Ghi ID model, ID scorers, nguồn `F_ref`, dataset/config hash và phiên bản từng extractor. Nếu đánh giá thêm downstream khác, tạo bảng riêng cho từng cấu hình đã khóa.

| Nguồn facet | Overall nDCG@10 | Problem | Task | Method | Dataset | Contribution | Facet macro |
|---|---:|---:|---:|---:|---:|---:|---:|
| Whole abstract baseline BO1/BF1 | — | — | — | — | — | — | — |
| F_ref | — | — | — | — | — | — | — |
| Qwen3-4B | — | — | — | — | — | — | — |
| Qwen3-8B | — | — | — | — | — | — | — |
| Qwen3-14B | — | — | — | — | — | — | — |
| Llama3.1-8B | — | — | — | — | — | — | — |
| Gemma2-9B | — | — | — | — | — | — | — |

Tên extractor trong bảng kế thừa danh sách của tài liệu nguồn. Khi chạy thực tế, ghi checkpoint, base/adapter, revision và policy extraction chính xác, đồng bộ với kết quả Exp A hiện hành. BO1/BF1 là baseline dùng văn bản gốc và chỉ cần tính một lần cho mỗi mô hình biểu diễn.

### Đầu ra thực nghiệm và tiêu chí hoàn thành

Đề xuất lưu dưới `results/exp_b/multifacet_v1/<dataset_id>/<run_id>/`, gồm config đã khóa, manifest runtime, full rankings, top100, per-query metrics, aggregate metrics, bootstrap, báo cáo chi phí và các bảng Markdown/CSV. Mỗi artifact chứa hoặc tham chiếu dataset/model/extractor/config hash để truy vết.

Thực nghiệm hoàn thành khi mọi cấu hình test đã khóa có đủ ranking cho candidate universe, evaluator xác minh ID và coverage, bảng kết quả có điểm thực tế và các lượt kết nối extractor dùng đúng downstream đã chọn. Các lựa chọn còn cần chốt trước khi chạy gồm model annotation, checkpoint Sentence-BERT, nguồn `F_ref`, phần cứng và ngân sách thực thi.
