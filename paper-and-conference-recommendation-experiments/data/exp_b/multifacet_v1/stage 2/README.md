# Exp B · Stage 2

Dùng [lệnh chạy hai giai đoạn](../README.md) để tạo lock mới. Nếu đã có các lock của lần chạy gốc trên máy, kiểm tra từ thư mục experiments bằng PowerShell. Các lock cũ nằm ngoài Git.

```powershell
$stage = "data/exp_b/multifacet_v1/stage 2"
python "$stage/run.py" --model sentence-bert --check-only
python "$stage/run.py" --model sentence-bert --output "results/exp_b/stage2_$(Get-Date -Format yyyyMMdd_HHmmss)"
```

## Quy trình

- Dùng release `reviewed_20261214` và `results/exp_b_reviewed_20261214/run_001/<model>/locked_config.json` trong multifacet_v1. Có thể đổi bằng `--dataset-dir` và `--lock`. Kiểm tra mã băm release, corpus, Silver và đối chiếu checkpoint khi chạy.
- Giữ trọng số và alpha của BO4 cho xếp hạng tổng thể, beta của BF4 cho xếp hạng theo từng khía cạnh. Chỉ chấm TEST, không chọn lại tham số. Dùng chung hàm mã hóa, xử lý facet thiếu, xếp hạng và tính chỉ số với Stage 1. TF-IDF học lại IDF trên văn bản của từng nguồn như quy trình Stage 1.
- Đọc cả hai tệp trong `data/shared_facets/<extractor>`. Kiểm tra mã băm của papers theo manifest. 50 bài mốc cũng nằm trong corpus 4.210 bài nên hai tệp phải cho cùng văn bản facet sau chuẩn hóa. Nếu khác, chương trình dừng để tránh thay đổi biểu diễn khi bài mốc làm ứng viên.
- BF4 macro là trung bình không trọng số của điểm năm khía cạnh. [Bảng kiểm thử TF-IDF](tfidf_check.csv) gồm nDCG@10 tổng thể, macro và từng khía cạnh.

## Đầu ra

Mặc định ghi vào `multifacet_v1/results/stage2/<model>/`. Dùng `--output <thư_mục_mới>` khi chạy lại để tránh ghi đè.
Mỗi nguồn có một tệp JSON chứa cấu hình, mã băm và điểm, một tệp JSONL chứa xếp hạng đầy đủ và chỉ số từng truy vấn. `summary.csv` tổng hợp nDCG@10 cho các nguồn đã chạy xong.
