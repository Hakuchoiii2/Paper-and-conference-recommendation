# Exp B · Stage 2

Chạy PowerShell từ thư mục `paper-and-conference-recommendation-experiments`.
Xem [môi trường ranking](../README.md) để cài thư viện tương ứng với encoder.

```powershell
$stage = "data/exp_b/multifacet_v1/stage 2"
python "$stage/run.py" --check-only
python "$stage/run.py"
```

Mặc định chạy Sentence-BERT cho Gemma9B, Llama8B, Qwen14B, Qwen4B và Qwen8B.
Lệnh kiểm tra chỉ đọc dữ liệu và cấu hình, không tải encoder. Có thể chạy riêng từng nguồn
hoặc thêm Silver để đối chiếu với Stage 1.

```powershell
python "$stage/run.py" --model tfidf --extractors silver Gemma9B Llama8B Qwen14B Qwen4B Qwen8B
python "$stage/run.py" --model specter2 --extractors Gemma9B --batch-size 8
python "$stage/test_stage2.py" -v
```

## Quy trình

- Dùng release `reviewed_20261214` và `results/exp_b_reviewed_20261214/run_001/<model>/locked_config.json` trong multifacet_v1. Có thể đổi bằng `--dataset-dir` và `--lock`. Kiểm tra mã băm release, corpus, Silver và đối chiếu checkpoint khi chạy.
- Giữ trọng số và alpha của BO4 cho xếp hạng tổng thể, beta của BF4 cho xếp hạng theo từng khía cạnh. Chỉ chấm TEST, không chọn lại tham số. Dùng chung hàm mã hóa, xử lý facet thiếu, xếp hạng và tính chỉ số với Stage 1. TF-IDF học lại IDF trên văn bản của từng nguồn như quy trình Stage 1.
- Đọc cả hai tệp trong `data/shared_facets/<extractor>`. Kiểm tra mã băm của papers theo manifest. 50 bài mốc cũng nằm trong corpus 4.210 bài nên hai tệp phải cho cùng văn bản facet sau chuẩn hóa. Nếu khác, chương trình dừng để tránh thay đổi biểu diễn khi bài mốc làm ứng viên.
- BF4 macro là trung bình không trọng số của điểm năm khía cạnh. [Bảng kiểm thử TF-IDF](tfidf_check.csv) gồm nDCG@10 tổng thể, macro và từng khía cạnh.

## Đầu ra

Mặc định ghi vào `multifacet_v1/results/stage2/<model>/`. Dùng `--output <thư_mục_mới>` khi chạy lại để tránh ghi đè.
Mỗi nguồn có một tệp JSON chứa cấu hình, mã băm và điểm, một tệp JSONL chứa xếp hạng đầy đủ và chỉ số từng truy vấn. `summary.csv` tổng hợp nDCG@10 cho các nguồn đã chạy xong.

