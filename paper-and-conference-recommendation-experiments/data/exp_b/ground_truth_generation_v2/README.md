# Ground truth generation v2

V2 chuẩn bị bài mốc cho quy trình hai lượt chấm độc lập, sau đó một LLM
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
    llm_a/                  # Lượt chấm độc lập thứ nhất
    llm_b/                  # Lượt chấm độc lập thứ hai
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

## 2. Nhãn của release reviewed_20261214

Theo mục 3.2.4, GPT-5.6 Luna chấm hai lượt trên 210.450 cặp theo sáu mục tiêu. GPT-6.0 Luna phân xử bất đồng có đủ căn cứ. Trong `reviewed_pairs.json`, 1.052.348 quyết định có nguồn `automatic`, 174.488 có nguồn `api` và 35.864 có nguồn `missing_silver`. Giữ riêng nhóm thiếu căn cứ khi kiểm tra nguồn nhãn.

Xem [hướng dẫn xuất release và chạy ranking](../multifacet_v1/README.md). Quy trình Top 100 và consensus của [phiên bản cũ](../ground_truth_generation/README.md) thuộc **LEGACY**.
