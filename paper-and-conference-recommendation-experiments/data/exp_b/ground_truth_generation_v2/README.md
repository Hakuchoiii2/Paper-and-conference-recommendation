# Ground truth generation v2

V2 chuẩn bị bài mốc cho quy trình hai LLM chấm/ranking độc lập, sau đó một LLM
reviewer tổng hợp. Code trong thư mục này **chỉ kiểm tra dữ liệu và chọn tối đa
50 bài mốc**; không trích xuất facet, lấy pool 100 bài, gọi LLM hay tạo consensus.
Flow cũ trong `../ground_truth_generation/` được giữ nguyên.

## Cấu trúc

```text
ground_truth_generation_v2/
  run_ground_truth.py       # Kiểm tra và chọn bài mốc
  test_selection.py         # Kiểm tra logic lọc/chọn/split
  README.md                 # Quy trình này
  output/                   # Sinh khi chạy: query, split và báo cáo
  llm_results/
    llm_a/                  # Kết quả độc lập của LLM A
    llm_b/                  # Kết quả độc lập của LLM B
  reviewed/                 # Kết quả cuối cùng sau reviewer
```

## 1. Kiểm tra dữ liệu và chọn bài mốc

Input mặc định: `../data_preparation/output/validated_silver.jsonl`.
Kiểm tra JSON, paper_id, trùng ID và kiểu dữ liệu của năm facet. Tất cả bản ghi
có cùng ID trùng đều bị loại; bản ghi lỗi được ghi vào báo cáo.

Chỉ bài có đủ **problem, task, method, dataset, contribution có nội dung sau khi
chuẩn hóa khoảng trắng** mới đủ điều kiện. Điều kiện này xét text, không yêu cầu
`facet_status == PRESENT`; một facet còn pending audit vẫn có thể có nội dung.

Giữ cách đo độ đa dạng của flow trước: MiniLM encode riêng problem/task/method,
chuẩn hóa L2; similarity = 0.4*cos(problem) + 0.3*cos(task) + 0.3*cos(method).
Dataset/contribution bắt buộc có nội dung nhưng không tham gia điểm chọn bài mốc.

Sắp ID rồi xáo bằng seed 42. Bài đầu theo thứ tự đã xáo; mỗi lượt sau chọn bài có
similarity lớn nhất với tập đã chọn thấp nhất. Mỗi cặp bài mốc phải có similarity
< 0.75; không lặp problem (không phân biệt hoa/thường) hoặc title không rỗng.
Không còn luân phiên nhóm 4/5 facet. Dừng ở 50 hoặc khi hết bài phù hợp; thiếu
quota vẫn thành công và ghi `shortfall`, không bổ sung bài thiếu facet.

Chia DEV = floor(30% số bài đã chọn), TEST = phần còn lại, seed 42. Nếu đủ 50
thì có 15 DEV / 35 TEST; số ít hơn sẽ có split nhỏ hơn tương ứng.

Chạy từ `data/exp_b` bằng Python có numpy, sentence-transformers, huggingface-hub
và torch. Model `sentence-transformers/all-MiniLM-L6-v2` phải có sẵn trong cache;
script không tự tải model từ mạng.

```powershell
# Chỉ kiểm tra, không cần thư viện embedding
python .\ground_truth_generation_v2\run_ground_truth.py --validate-only --destination .\ground_truth_generation_v2\validation_only

# Kiểm tra và chọn bài mốc
python .\ground_truth_generation_v2\run_ground_truth.py

# Kiểm tra logic (không cần tải MiniLM)
python -m unittest discover -s .\ground_truth_generation_v2 -v
```

Đường dẫn mặc định tính từ vị trí script. `--input`/`--destination` tương đối
tính từ thư mục đang chạy. Không ghi đè thư mục đích có dữ liệu; dùng đích mới.

Đầu ra trong `output/`:

- `data_validation_report.json`: số hợp lệ, thiếu facet, thiếu metadata, hash nguồn.
- `invalid_records.jsonl`: bản ghi lỗi/trùng ID và lý do.
- `selected_queries.jsonl`: paper_id, title, abstract, năm facet và split.
- `query_split.json`: ID theo DEV/TEST và seed.
- `query_selection_report.json`: số đã chọn, shortfall, model revision, quy tắc.

Title/abstract chỉ được giữ nếu có trong silver, không tự đọc nguồn khác để điền.
Muốn tạo input LLM có văn bản gốc, ghép ID đã chọn với
`../data_preparation/input/papers.jsonl` theo `paper_id` ở bước chuẩn bị riêng.

## 2. Hai LLM chấm và ranking độc lập

Đây là quy trình làm tiếp bên ngoài script, chưa được tự động hóa:

1. Khóa danh sách bài mốc và split sau khi chọn, kể cả khi ít hơn 50.
2. Dùng corpus cố định từ `data_preparation/input/papers.jsonl`, giữ paper_id,
   title và abstract gốc; đối chiếu IDs với validated silver. Corpus ứng viên
   không bị giới hạn chỉ còn những bài đủ năm facet.
3. Cho A/B cùng dữ liệu, cùng rubric grade 0–3 và cùng yêu cầu đầu ra. Mỗi query
   xét toàn corpus, loại chính nó. Corpus hiện có 4.210 bài thì còn 4.209
   candidates/query. Không dùng pool 100 candidates từ flow cũ.
4. A/B làm độc lập, không xem kết quả của nhau; ghi model/version, prompt,
   tham số và thời điểm chạy vào thư mục tương ứng.
5. Lưu kết quả vào `llm_results/llm_a/` và `llm_results/llm_b/`.

Định dạng bàn giao đề xuất: JSONL, mỗi dòng có `query_id`, `candidate_id`,
`grade` (0–3), `rank`, `reason`. Giữ đầy đủ các cặp để reviewer đối chiếu,
kiểm tra ID, không trùng, rank liên tiếp, không chứa chính query và đủ số lượng.
Đây là quy ước bàn giao, script chọn bài mốc không tạo/kiểm tra kết quả LLM.

## 3. Reviewer chốt ground truth

Reviewer nhận cùng văn bản gốc, rubric và kết quả A/B; đối chiếu grade/rank,
giải quyết bất đồng với lý do và evidence. Ghi rõ trường hợp dùng heuristic,
không gọi đó là review trực tiếp bằng LLM. Lưu kết quả trong `reviewed/`:

- Nhãn cuối đầy đủ, giữ `grade_a`, `grade_b`, `final_grade`, lý do và evidence.
- Consensus Top 100/query (nếu cần tương thích cách đánh giá hiện tại).
- Ghi chú review, model reviewer, rubric, quy tắc xử lý bất đồng và hạn chế.

Giữ nguyên ground truth đã chốt khi so sánh khả năng trích xuất facet của các LLM.
Mỗi extractor nhận cùng văn bản gốc; ranker, encoder, corpus, split và cấu hình
đánh giá phải được cố định. Nếu chỉ lưu nhãn Top 100, phải báo độ phủ nhãn khi
đánh giá các ranking mới.

V2 không tự thay input của `ranking/run_dev_test.py`. Runner hiện tại vẫn dùng
query split và consensus trong folder cũ. Chỉ chuyển sang v2 khi đã có kết quả
A/B, review hoàn chỉnh và đã cập nhật đường dẫn cùng kiểm tra ID tương ứng.
