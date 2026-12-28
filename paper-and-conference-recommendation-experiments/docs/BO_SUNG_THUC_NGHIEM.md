# Bảng thực nghiệm bổ sung cho tìm kiếm bài báo và khuyến nghị hội nghị

Đã kiểm tra đủ **202/202 cấu hình Stage 1** gồm 72 cấu hình tìm kiếm bài báo và 130 cấu hình khuyến nghị hội nghị. Hai lượt chấm trực tiếp CE1 và CE2 bao phủ 201 truy vấn TEST và 846.009 cặp. Stage 2 hoàn tất cho cả năm nguồn trích xuất. Điểm TEST chỉ dùng để báo cáo, tham số được chọn trên DEV hoặc CV.

| Phần | Đã có | Bổ sung | Tổng Stage 1 |
|---|---:|---:|---:|
| Exp B tổng thể | 12 | 28 + CE1 | 41 |
| Exp B theo facet | 12 | 18 + CE2 | 31 |
| Conference Paper-First | 48 | 32 | 80 |
| Conference Venue Centroid | 0 | 20 | 20 |
| Conference Facet-First | 0 | 30 | 30 |
| **Tổng** | **72** | **130** | **202** |

Chỉ tính một lần mỗi tổ hợp phương pháp, encoder và cách gộp. Bảng tham số cố định, bootstrap, Stage 2 và CE3 tùy chọn nằm ngoài 202 cấu hình. Dùng lại [Exp A](../data/exp_a/final/results/llm_experiment_metrics.csv), [Exp B cũ](../data/exp_b/multifacet_v1/results/exp_b_reviewed_20261214/ExpB_20261214.csv) và [Conference cũ](../results/conference_multifacet_v1/run_001/README.md). Không chạy lại trích xuất LLM.

## Kết quả chính

- **Tìm kiếm tổng thể.** SBERT Full đạt 0,6975 nDCG@10. BO8 với SBERT cho cùng thứ hạng vì DEV chọn α = 1.
- **Tìm kiếm theo facet.** BGE BF4 đạt 0,5616 macro nDCG@10. Với cả năm phương pháp biểu diễn, BF4 đều cao hơn BF7 khi mỗi công thức được tối ưu riêng trên DEV.
- **Hội nghị.** Trong bảng BO4 chọn tham số bằng CV, BGE với Temperature Softmax đạt Hit@3 cao nhất ở mức 60,12% (101/168 bài). Cùng encoder, Venue Centroid đạt 56,55% (95/168 bài), hai biến thể Facet-First cùng đạt 55,36% (93/168 bài).
- **Cross-encoder.** CE1 và CE2 đều thấp hơn đối chứng SBERT tương ứng ở mục D1. Kết quả áp dụng cho cách chấm trực tiếp toàn bộ 4.209 ứng viên với giới hạn chung 512 token cho mỗi cặp. Thực nghiệm này chưa đánh giá việc dùng reranker trên danh sách rút gọn.

## A. Biểu diễn và nguồn facet

| Cột | Checkpoint hoặc phương pháp | Cách dùng |
|---|---|---|
| TF-IDF | word unigram, L2 | Conference fit riêng trên phần tham chiếu của từng fold |
| SBERT | sentence-transformers/all-mpnet-base-v2 | Dùng lại cache gốc |
| SPECTER2 | allenai/specter2_base + allenai/specter2 | CLS với adapter |
| BGE | [BAAI/bge-base-en-v1.5](https://huggingface.co/BAAI/bge-base-en-v1.5) | CLS, không instruction |
| E5 | [intfloat/e5-base-v2](https://huggingface.co/intfloat/e5-base-v2) | Mean pooling, thêm `query: ` hai phía cho trường có nội dung |
| CE | [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | Chấm trực tiếp cặp, tối đa 512 token chung, logit, FP16 trên CUDA |

Stage 1 dùng Validated Silver. Full là tiêu đề và abstract. Năm facet theo thứ tự Problem, Task, Method, Dataset, Contribution. Dense embedding chuẩn hóa L2, dùng cosine. Hai tác vụ chia sẻ cache dense khi nội dung giống nhau. Stage 2 giữ nguyên nhãn và thay cả hai phía bằng cùng một nguồn trích xuất.

## B. Tìm kiếm bài báo

Release `reviewed_20261214` có 4.210 bài. Mỗi anchor có 4.209 ứng viên. Chia 15 anchor DEV và 35 TEST. Chỉ dùng truy vấn đủ điều kiện của release. TEST gồm 35 Overall và 166 theo facet (35, 35, 34, 28, 34). Xếp hạng trên đủ ứng viên trước, loại nhãn null theo mục tiêu khi tính nDCG. Phá hòa bằng paper ID tăng dần.

### B1. Overall, nDCG@10

| ID và phương pháp | TF-IDF | SBERT | SPECTER2 | BGE | E5 |
|---|---:|---:|---:|---:|---:|
| BO1 Full | .3687 | .6975 | .6463 | .6889 | .5901 |
| BO2 Trung bình năm facet | .2227 | .5599 | .5594 | .4811 | .3499 |
| BO3 Facet có trọng số | .3119 | .6212 | .5575 | .5676 | .4956 |
| BO4 Full + facet có trọng số | .4058 | .6925 | .6475 | .6836 | .5710 |
| BO5 RRF năm facet | .1806 | .5350 | .5838 | .4874 | .3550 |
| BO6 RRF năm facet có trọng số | .3106 | .6068 | .5577 | .5519 | .5009 |
| BO7 RRF đều sáu danh sách | .2315 | .5802 | .6297 | .5426 | .4336 |
| BO8 RRF Full + facet có trọng số | .3506 | .6975 | .6362 | .6736 | .5852 |

### B2. Theo khía cạnh, macro nDCG@10

Tính trung bình mỗi facet riêng rồi lấy trung bình đều năm facet.

| ID và phương pháp | TF-IDF | SBERT | SPECTER2 | BGE | E5 |
|---|---:|---:|---:|---:|---:|
| BF1 Full | .3019 | .5283 | .5132 | .5354 | .4500 |
| BF3 Target → Target | .2411 | .3900 | .3234 | .3786 | .3290 |
| BF4 Kết hợp điểm Full và Target | .3611 | .5501 | .5192 | .5616 | .4827 |
| BF5 Target → Full | .2900 | .4378 | .3695 | .4132 | .3808 |
| BF6 RRF đều Full và Target | .3168 | .5164 | .4587 | .5204 | .4345 |
| BF7 RRF có trọng số | .3186 | .5328 | .5095 | .5354 | .4500 |

### B3. Cross-encoder độc lập

| ID | Query → Candidate | Cặp TEST | nDCG@10 |
|---|---|---:|---:|
| CE1 | Full → Full | 147.315 | 0.2561 |
| CE2 | Target → Full | 698.694 | 0.3647 |
| CE3 | Target → Target | 698.694 | Tùy chọn, chưa bật |

CE2 dùng Full hai phía nếu query thiếu Target. CE3 cũng bù Full hai phía nếu candidate thiếu Target. Không cắt danh sách ứng viên theo top-k. Lưu riêng từng truy vấn sau khi chấm đủ cặp. Chỉ tính điểm tổng khi đủ truy vấn.

### B4. Đối chứng công thức

Với mỗi kênh, bù điểm Full khi một bên thiếu facet rồi đổi điểm thành `1 / (60 + rank)`, rank bắt đầu từ 1 theo [RRF](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf). BO5–BO8 lần lượt kết hợp như BO2, BO3, trung bình đều sáu kênh và BO4. BF6 dùng 50/50. BF7 chọn β trên DEV. Tối ưu riêng RRF bằng cùng hàm DEV, lưới trọng số bước 0,1 với 1.001 tổ hợp, α và β từ 0 đến 1 bước 0,1.

| Đối chứng giữ nguyên trọng số của BO4/BF4 | TF-IDF | SBERT | SPECTER2 | BGE | E5 |
|---|---:|---:|---:|---:|---:|
| BO8_fixed | .3742 | .6934 | .6433 | .6724 | .5806 |
| BF7_fixed | .3210 | .5292 | .5095 | .5449 | .4533 |

Khi tối ưu riêng, BO8 của SBERT có α = 1 và BF7 của BGE, E5 có β = 1. Ba dòng đó chỉ dùng Full. Trên BGE, BF4 tăng 0,0263 so với BF1, khoảng bootstrap 95% [0,0120, 0,0393]. Khoảng tin cậy từng cặp chưa hiệu chỉnh đa kiểm định.

## C. Khuyến nghị hội nghị

602 bài lịch sử đến 2015, 168 bài TEST từ 2016 đến 2019, 30 hội nghị. Giữ stratified 5-fold CV, seed 42. Hội nghị ít nhất chỉ có ba bài nên một số fold không có truy vấn cho mọi hội nghị. Xếp ưu tiên theo trung bình Hit@3, MRR, Macro Hit@3 trên CV. Báo cáo thêm Hit@1 và Hit@5. Nhãn là hội nghị đã công bố bài.

### C1. Ma trận cấu hình và Hit@3 TEST (%) cho BO4 chọn tham số qua CV

| Cách gộp | Biểu diễn | Số ô | TF-IDF | SBERT | SPECTER2 | BGE | E5 |
|---|---|---:|---:|---:|---:|---:|---:|
| C1 Sum KNN | BO1–4 | 20 | 47.62 | 52.38 | 52.98 | 57.14 | 53.57 |
| C2 Temperature Softmax | BO1–4 | 20 | 47.62 | 54.76 | 53.57 | 60.12 | 54.17 |
| C3 Prior Normalization | BO1–4 | 20 | 38.10 | 42.86 | 53.57 | 50.00 | 46.43 |
| C4 Per-Venue Top-m | BO1–4 | 20 | 45.24 | 50.60 | 48.81 | 52.38 | 54.17 |
| C5 Venue Centroid | BO1–4 | 20 | 51.19 | 54.76 | 55.36 | 56.55 | 54.76 |
| C6 Facet-First + fallback | BO2–4 | 15 | 46.43 | 53.57 | 52.98 | 55.36 | 54.17 |
| C7 Facet-First + valid-only | BO2–4 | 15 | 46.43 | 55.36 | 52.98 | 55.36 | 54.76 |

- C1–C4 gọi lại bộ tìm tham số hiện có cho BGE và E5. Ba encoder cũ đọc CSV và dự đoán lưu sẵn.
- C5 tính vector trung bình chuẩn hóa theo từng hội nghị và kênh, chỉ dùng bài tham chiếu hợp lệ trong fold. Query thiếu kênh hoặc không có tâm hợp lệ thì dùng cosine Full của hội nghị.
- C6 tính trung bình top 3 theo từng kênh trong mỗi hội nghị sau khi bù Full từng cặp. Sau đó mới kết hợp các kênh. C7 lọc bài thiếu kênh trước khi lấy top 3, dùng toàn bộ nếu có dưới ba bài, bù Full cấp hội nghị khi không có cặp hợp lệ.
- Không thêm BO1 cho C6–C7 vì trùng C4 với m = 3. Với BO4, điểm Full cũng lấy top 3 độc lập.

### C2. Đối chứng giữ nguyên tham số

Bảng `fixed_hparams_summary.csv` dùng k = 30, τ = 0,05, prior power = 0,5, m = 3. Đọc trọng số cũ từ bảng 6.1. Với BGE và E5, chọn trọng số của cấu hình Paper-First ưu tiên cao nhất trên CV theo từng BO rồi giữ chung cho bảy cách gộp. So C4 với C6 để đo thứ tự gộp, C6 với C7 để đo chính sách thiếu. Không trộn bảng này với bảng tối ưu riêng.

## D. Stage 2 và phân tích

| Tác vụ | Đối chứng cũ | Phần mới | Encoder giữ cố định |
|---|---|---|---|
| Exp B | BO4, BF4 | BO8_fixed, BF7_fixed | SBERT |
| Conference | BO4 Temperature Softmax | Centroid, Facet-First fallback, Facet-First valid-only | SPECTER2 |

Dùng năm nguồn Gemma9B, Llama8B, Qwen4B, Qwen8B, Qwen14B. Có 35 ô theo kế hoạch chính, thêm 5 ô cho biến thể xử lý thiếu thứ hai. 15 ô đọc từ kết quả cũ, 25 ô mới. Giữ nguyên trọng số gốc để đối chiếu extractor, vì BO8 tối ưu riêng trên SBERT bỏ hoàn toàn tín hiệu facet. Đối chiếu với Silver cùng trọng số trong bảng cố định.

- Bảng chi tiết Exp B lưu từng facet. Bootstrap ghép cặp 5.000 mẫu, seed 42, lấy mẫu theo anchor, giữ các facet cùng anchor đi chung. CE1 và CE2 so với SBERT BO4 và BF4.
- Conference bootstrap theo bài TEST cho BO4 với tham số CV riêng. Phân nhóm theo số bài lịch sử của hội nghị, Head ≥ 20, Mid 5–19, Tail ≤ 4. Coverage trong `profiles.json` đếm cặp query–venue có ít nhất một bài hợp lệ cho facet. Đây là độ phủ, không phải số cặp bài đã bù Full.
- Spearman giữa F1 và điểm downstream chỉ mang tính thăm dò với n = 5. Bỏ qua cột hằng hoặc chưa đủ năm nguồn. Thời gian lưu cùng JSON phụ thuộc vào cache và tải GPU đồng thời. Chưa có benchmark cô lập về VRAM, latency và dung lượng index.

### D1. Kết quả đối chứng sau khi hoàn tất

CE1 dùng nDCG@10 tổng thể. CE2 dùng trung bình đều năm facet. Chênh lệch được tính trước khi làm tròn.

| So sánh | Cross-encoder | SBERT | Chênh lệch | Khoảng 95% |
| --- | ---: | ---: | ---: | ---: |
| CE1 so với SBERT BO4 | 0.2561 | 0.6925 | -0.4365 | [-0.5338, -0.3324] |
| CE2 so với SBERT BF4 | 0.3647 | 0.5501 | -0.1853 | [-0.2401, -0.1274] |

| CE2 theo facet | Problem | Task | Method | Dataset | Contribution |
| --- | ---: | ---: | ---: | ---: | ---: |
| nDCG@10 | 0.3952 | 0.3986 | 0.3710 | 0.3400 | 0.3188 |

### D2. Ảnh hưởng của extractor với trọng số cố định

Exp B dùng SBERT. Các cột ghi nDCG@10 tổng thể cho BO và macro nDCG@10 cho BF.

| Extractor | BO4 | BO8_fixed | BF4 | BF7_fixed |
| --- | ---: | ---: | ---: | ---: |
| Qwen4B | 0.7011 | 0.6967 | 0.5355 | 0.5190 |
| Qwen8B | 0.7022 | 0.6961 | 0.5364 | 0.5216 |
| Qwen14B | 0.7000 | 0.7013 | 0.5338 | 0.5146 |
| Llama8B | 0.7001 | 0.6955 | 0.5312 | 0.5135 |
| Gemma9B | 0.7006 | 0.6985 | 0.5376 | 0.5242 |

Conference dùng SPECTER2. Mỗi ô ghi Hit@3 (%) / MRR.

| Extractor | Paper-First | Centroid | Facet-First | Valid-only |
| --- | ---: | ---: | ---: | ---: |
| Qwen4B | 53.57 / 0.4516 | 51.79 / 0.4361 | 51.79 / 0.4632 | 51.19 / 0.4568 |
| Qwen8B | 54.17 / 0.4449 | 47.02 / 0.4270 | 54.17 / 0.4640 | 54.17 / 0.4577 |
| Qwen14B | 52.38 / 0.4535 | 50.00 / 0.4320 | 52.38 / 0.4636 | 52.98 / 0.4542 |
| Llama8B | 54.17 / 0.4487 | 51.79 / 0.4381 | 55.36 / 0.4633 | 55.36 / 0.4583 |
| Gemma9B | 54.17 / 0.4504 | 48.21 / 0.4299 | 54.17 / 0.4666 | 54.76 / 0.4670 |

## E. Chạy tiếp từ thư mục paper-and-conference-recommendation-experiments

Môi trường đã chạy dùng Python 3.12, torch 2.6.0+cu124, sentence-transformers 4.1.0, transformers 4.51.3, adapters 1.2.0, numpy, scipy, scikit-learn và sentencepiece. Dùng Python của môi trường này hoặc thay biến `$py` bằng Python tương thích.

```powershell
$py = '../../../TEMP/ds300-extra/Scripts/python.exe'
$env:PYTHONUTF8 = '1'
$env:OPENBLAS_NUM_THREADS = '1'
& $py -m data.exp_b.multifacet_v1.ranking.extra --plan --cross CE1 CE2
& $py -m scripts.conference_recommendation.extra --plan
```

Lệnh plan chỉ kiểm tra tệp hoàn tất. Nếu tiến trình đang chạy thì ô của nó vẫn hiện trong danh sách. Tránh mở hai tiến trình cho cùng một ô. Khi cần tiếp tục sau gián đoạn, chạy theo thứ tự sau.

```powershell
& $py -m data.exp_b.multifacet_v1.ranking.extra
& $py -m scripts.conference_recommendation.extra
& $py -m data.exp_b.multifacet_v1.ranking.extra_stage2
& $py -m scripts.conference_recommendation.extra_stage2
& $py -m data.exp_b.multifacet_v1.ranking.extra --cross-only --cross CE1 CE2
& $py -m scripts.conference_recommendation.extra_report
```

Có thể giới hạn `--models tfidf sentence-bert specter2 bge e5` bằng tập con. Không bật CE3 mặc định. Exp B bỏ qua theo phương pháp, CE theo truy vấn, Conference theo nhóm profiles hoặc paper của từng encoder và Stage 2 theo extractor. Kết quả được ghi nguyên tử theo đơn vị đó. CV bị dừng trước khi lưu lock sẽ chạy lại phần tìm tham số còn dang dở của nhóm. Không tái sử dụng thư mục này nếu đổi release hoặc giao thức.

### Tệp kết quả trên GitHub

Hai thư mục `extra_v1` lưu các bảng CSV, cấu hình đã chọn và kết quả JSON. [CE1](../data/exp_b/multifacet_v1/results/extra_v1/cross/CE1.json) và [CE2](../data/exp_b/multifacet_v1/results/extra_v1/cross/CE2.json) đã chứa toàn bộ kết quả theo truy vấn. Cache vector, log và checkpoint tạm của từng truy vấn được giữ trên máy chạy.

Đọc trực tiếp các bảng dưới đây sau khi clone. Để tính lại trên dữ liệu gốc, cần khôi phục [release và kết quả Stage 1 của Exp B](../data/exp_b/multifacet_v1/README.md), gồm `releases/reviewed_20261214` và `results/exp_b_reviewed_20261214/run_001`. Lệnh `extra_report` đọc điểm từng truy vấn từ lần chạy gốc để tính bootstrap. Có thể thêm `--watch` để cập nhật CSV khi có kết quả mới.

| Nội dung | Tệp |
|---|---|
| B1–B4, từng facet, khoảng tin cậy và Stage 2 | [summary.csv](../data/exp_b/multifacet_v1/results/extra_v1/summary.csv), [bootstrap.csv](../data/exp_b/multifacet_v1/results/extra_v1/bootstrap.csv), [stage2.csv](../data/exp_b/multifacet_v1/results/extra_v1/stage2.csv) |
| C1, C2 | [summary.csv](../results/conference_multifacet_v1/extra_v1/summary.csv), [fixed_hparams_summary.csv](../results/conference_multifacet_v1/extra_v1/fixed_hparams_summary.csv) |
| Phân tích Conference | [bootstrap.csv](../results/conference_multifacet_v1/extra_v1/bootstrap.csv), [tiers.csv](../results/conference_multifacet_v1/extra_v1/tiers.csv), [stage2.csv](../results/conference_multifacet_v1/extra_v1/stage2.csv) |
| Liên hệ với Exp A | [downstream.csv](../results/conference_multifacet_v1/extra_v1/downstream.csv), [correlations.csv](../results/conference_multifacet_v1/extra_v1/correlations.csv) |
