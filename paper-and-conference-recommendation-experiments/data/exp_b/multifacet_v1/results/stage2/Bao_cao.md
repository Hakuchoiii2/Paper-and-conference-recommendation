# Exp B · Stage 2

## Kết quả trên TEST

Mỗi encoder dùng tham số BO4 và BF4 đã khóa trên DEV của reviewed_20261214. Mỗi nguồn dùng cùng 35 bài mốc TEST, mỗi bài so với 4.209 ứng viên. BO4 đo nDCG@10 tổng thể. BF4 lấy trung bình nDCG@10 của 5 khía cạnh với trọng số bằng nhau, chỉ tính truy vấn đủ điều kiện. Điểm càng cao càng tốt.

### sentence-bert

| Nguồn | BO4 | BF4 macro | Problem | Task | Method | Dataset | Contribution |
|---|---:|---:|---:|---:|---:|---:|---:|
| silver | 0.6925 | 0.5501 | 0.6048 | 0.6431 | 0.4874 | 0.3769 | 0.6381 |
| Gemma9B | 0.7006 | 0.5376 | 0.5832 | 0.6469 | 0.4852 | 0.3488 | 0.6241 |
| Llama8B | 0.7001 | 0.5312 | 0.5723 | 0.6313 | 0.4918 | 0.3473 | 0.6135 |
| Qwen14B | 0.7000 | 0.5338 | 0.5811 | 0.6315 | 0.4957 | 0.3488 | 0.6121 |
| Qwen4B | 0.7011 | 0.5355 | 0.5833 | 0.6410 | 0.4847 | 0.3472 | 0.6213 |
| Qwen8B | 0.7022 | 0.5364 | 0.5937 | 0.6379 | 0.4873 | 0.3483 | 0.6149 |

Sai lệch nDCG@10 lớn nhất của Silver so với Stage 1 trên 201 truy vấn là 4.44089e-16.

- BO4 · Qwen8B so với Qwen4B đạt chênh lệch +0.0011, khoảng 95% [-0.0065, +0.0098].
- BO4 · Qwen8B so với silver đạt chênh lệch +0.0097, khoảng 95% [-0.0011, +0.0225].
- BF4 · Gemma9B so với Qwen8B đạt chênh lệch +0.0012, khoảng 95% [-0.0066, +0.0090].
- BF4 · Gemma9B so với silver đạt chênh lệch -0.0124, khoảng 95% [-0.0268, +0.0019].

### specter2

| Nguồn | BO4 | BF4 macro | Problem | Task | Method | Dataset | Contribution |
|---|---:|---:|---:|---:|---:|---:|---:|
| silver | 0.6475 | 0.5192 | 0.5896 | 0.6014 | 0.4229 | 0.3920 | 0.5904 |
| Gemma9B | 0.6473 | 0.5191 | 0.5774 | 0.6006 | 0.4391 | 0.3755 | 0.6029 |
| Llama8B | 0.6485 | 0.5163 | 0.5969 | 0.5819 | 0.4390 | 0.3680 | 0.5954 |
| Qwen14B | 0.6428 | 0.5191 | 0.5911 | 0.5921 | 0.4397 | 0.3795 | 0.5933 |
| Qwen4B | 0.6439 | 0.5145 | 0.5951 | 0.5725 | 0.4438 | 0.3803 | 0.5808 |
| Qwen8B | 0.6427 | 0.5198 | 0.5942 | 0.5932 | 0.4380 | 0.3744 | 0.5991 |

Sai lệch nDCG@10 lớn nhất của Silver so với Stage 1 trên 201 truy vấn là 3.33067e-16.

- BO4 · Llama8B so với Gemma9B đạt chênh lệch +0.0013, khoảng 95% [-0.0093, +0.0130].
- BO4 · Llama8B so với silver đạt chênh lệch +0.0010, khoảng 95% [-0.0131, +0.0150].
- BF4 · Qwen8B so với Qwen14B đạt chênh lệch +0.0006, khoảng 95% [-0.0063, +0.0070].
- BF4 · Qwen8B so với silver đạt chênh lệch +0.0005, khoảng 95% [-0.0099, +0.0107].

### tfidf

| Nguồn | BO4 | BF4 macro | Problem | Task | Method | Dataset | Contribution |
|---|---:|---:|---:|---:|---:|---:|---:|
| silver | 0.4058 | 0.3611 | 0.3966 | 0.3623 | 0.3581 | 0.3700 | 0.3182 |
| Gemma9B | 0.3861 | 0.3172 | 0.3105 | 0.4019 | 0.3236 | 0.2473 | 0.3026 |
| Llama8B | 0.3703 | 0.3118 | 0.2910 | 0.3651 | 0.3501 | 0.2469 | 0.3059 |
| Qwen14B | 0.3783 | 0.3141 | 0.3057 | 0.3746 | 0.3235 | 0.2468 | 0.3200 |
| Qwen4B | 0.3680 | 0.3148 | 0.2912 | 0.3637 | 0.3523 | 0.2483 | 0.3186 |
| Qwen8B | 0.3661 | 0.3146 | 0.2835 | 0.3682 | 0.3488 | 0.2393 | 0.3331 |

Sai lệch nDCG@10 lớn nhất của Silver so với Stage 1 trên 201 truy vấn là 0.

- BO4 · Gemma9B so với Qwen14B đạt chênh lệch +0.0078, khoảng 95% [-0.0074, +0.0228].
- BO4 · Gemma9B so với silver đạt chênh lệch -0.0197, khoảng 95% [-0.0736, +0.0293].
- BF4 · Gemma9B so với Qwen4B đạt chênh lệch +0.0024, khoảng 95% [-0.0142, +0.0186].
- BF4 · Gemma9B so với silver đạt chênh lệch -0.0439, khoảng 95% [-0.0693, -0.0162].

## Cách đọc kết quả

Khoảng 95% dùng bootstrap ghép cặp 10.000 lần theo bài mốc, seed 42. Mỗi lần lấy lại cùng các bài mốc cho hai nguồn và tính lại trung bình từng khía cạnh. Khoảng chứa 0 cho thấy thứ tự có thể đổi theo mẫu. Đây là phân tích mô tả sau khi xếp hạng trên TEST, chưa hiệu chỉnh cho nhiều so sánh.

Giữ nguyên fallback của nguồn. Khi không tính được điểm facet cho một cặp, dùng độ tương đồng title và abstract của cặp đó. TF-IDF fit lại từ vựng và IDF cho từng nguồn. Qwen8B gồm 1.235 bài gốc và 2.974 bài bổ sung từ lần chạy khác.