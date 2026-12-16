# Báo cáo tổng hợp ExpB – Từ xây dựng dữ liệu đến gợi ý bài báo khoa học

**Ngày 14/12/2026** · Bộ dữ liệu `reviewed_20261214` · Lần chạy `run_001` · [Bảng điểm Dev và Test](ExpB_20261214.csv)

## 1. Mục tiêu và kết quả chính

ExpB xét hai nhu cầu của người đọc. Khi tìm bài liên quan **tổng thể** (BO), người đọc chỉ cung cấp một bài mốc. Khi tìm theo **khía cạnh** (BF), người đọc chọn thêm một tiêu chí, chẳng hạn tìm bài dùng cùng phương pháp dù nghiên cứu vấn đề khác. Thực nghiệm kiểm tra liệu thông tin trích xuất theo khía cạnh có giúp xếp đúng các bài liên quan lên đầu danh sách hay không.

| Câu hỏi | Kết quả trên Test |
|---|---|
| Cấu hình nào có điểm tổng thể cao nhất? | Sentence-BERT BO1 đạt 0,6975 nDCG@10. BO4 được chọn trên Dev đạt 0,6925 với cùng mô hình. |
| Bổ sung khía cạnh mục tiêu có giúp ích? | BF4 đứng đầu cả ba mô hình theo macro nDCG@10. Sentence-BERT BF4 đạt 0,5501 và vượt BF1 ở cả năm khía cạnh. |
| Mức tăng có ổn định qua các bài mốc? | Khoảng tin cậy 95% của BF4 − BF1 nằm trên 0 với TF-IDF và Sentence-BERT. Với SPECTER2, khoảng này chứa 0. |

## 2. Xây dựng và kiểm tra dữ liệu bài báo

### 2.1. Nguồn và đơn vị dữ liệu

Kho đầu vào gồm **4.210 bài** thuộc lĩnh vực công nghệ thông tin, trong đó 4.182 bài có nguồn CSFCube và 28 bài có nguồn SciFact. Mỗi bản ghi trong `papers.jsonl` có mã `paper_id`, tiêu đề, tóm tắt, năm và thông tin nguồn. Mã bài liên kết văn bản gốc với năm trường trích xuất trong `silver_facets.jsonl`. Các trường này gọi là *silver* vì chúng cần được kiểm tra trước khi sử dụng.

| Khía cạnh | Câu hỏi dùng để phân biệt | Có nội dung (PRESENT) | Không được đề cập | Chưa rà soát | Thiếu nguồn |
|---|---|---:|---:|---:|---:|
| Problem | Bài báo giải quyết vấn đề gì? | 4.182 | 0 | 27 | 1 |
| Task | Hệ thống cần thực hiện nhiệm vụ gì? | 3.921 | 78 | 210 | 1 |
| Method | Tác giả sử dụng phương pháp nào? | 3.945 | 106 | 158 | 1 |
| Dataset | Bài báo dùng bộ dữ liệu nào? | 2.145 | 1.902 | 162 | 1 |
| Contribution | Đóng góp được nêu là gì? | 4.021 | 42 | 146 | 1 |

Theo [báo cáo chất lượng dữ liệu](../../../data_preparation/output/data_quality_report.json), chỉ 50,95% số bài có trường Dataset ở trạng thái PRESENT. Có 1.902 bài được ghi nhận là không đề cập bộ dữ liệu. Một bài có thể sử dụng dữ liệu nhưng không nêu tên trong phần văn bản được cung cấp. Vì vậy, thiếu thông tin Dataset chưa đủ để kết luận hai bài dùng dữ liệu khác nhau.

### 2.2. Kiểm tra các khía cạnh đã trích xuất

1. Kiểm tra cấu trúc bản ghi, đối chiếu mã bài và tách văn bản nguồn thành câu.
2. Mã hóa nội dung thành vector, tìm câu làm bằng chứng cho từng khía cạnh và kiểm tra mức độ phù hợp ngữ nghĩa bằng Qwen.
3. Tổng hợp quyết định, chuyển các trường cần xem xét sang bước rà soát và hợp nhất điều chỉnh vào `validated_silver.jsonl`. [Nhật ký kiểm tra có hỗ trợ](../../../data_preparation/human_review/assisted_qc_summary.json) ghi nhận 1.572 mục, gồm 1.239 mục giữ nguyên, 311 mục sửa và 22 mục loại.
4. Đối chiếu với bộ 400 bài tham chiếu, gồm 280 bài hiệu chỉnh và 120 bài đánh giá riêng. Đây là phép kiểm tra chất lượng dữ liệu trích xuất, tách biệt với tập Test xếp hạng ở phần 3.

Sau hợp nhất, 3.843 bài có trạng thái đã xác thực, 367 bài còn cần rà soát và không có bài bị loại toàn bộ. Kho xếp hạng vẫn giữ 4.210 bài. [Đánh giá trên 120 bài](../../../data_preparation/evaluation/audit_evaluation_report.json) cho thấy bộ kiểm tra tự động bỏ sót 52 trường Dataset và 8 trường Problem bị đánh dấu thiếu căn cứ trong phép đối chiếu. Do đó, trạng thái đã qua xử lý chưa bảo đảm mọi trường đều chính xác.

## 3. Chọn bài mốc và xây dựng nhãn liên quan

### 3.1. Chọn 50 bài mốc

[Báo cáo kiểm tra đầu vào](../../../ground_truth_generation_v2/output/data_validation_report.json) ghi nhận 4.210 bản ghi hợp lệ về cấu trúc. Trong đó 2.423 bài có đủ năm trường không rỗng, còn 1.787 bài không vào nhóm chọn bài mốc. Các bài này vẫn có thể là ứng viên.

[Quy trình chọn bài](../../../ground_truth_generation_v2/output/query_selection_report.json) dùng all-MiniLM-L6-v2 với seed 42. Điểm tương đồng dùng 40% Problem, 30% Task và 30% Method. Mỗi lượt ưu tiên bài có độ tương đồng lớn nhất với nhóm đã chọn thấp nhất, đồng thời áp dụng ngưỡng dưới 0,75 để hạn chế các bài mốc quá giống nhau. Kết quả gồm **15 bài Dev và 35 bài Test**. Dev dùng để chọn trọng số, Test dùng để báo cáo kết quả sau khi khóa cấu hình.

**Lưu ý về phiên bản.** Mã SHA-256 của tệp silver trong báo cáo chọn bài bắt đầu bằng `43c35ce8`, còn bản dùng cho cả ba mô hình xếp hạng bắt đầu bằng `c4c37506`. Hai tệp khác nhau ở mức byte. Điều kiện “đủ năm trường” thuộc bước chọn ban đầu. Khi xuất bộ đánh giá, chương trình kiểm tra lại từng tiêu chí theo dữ liệu đã rà soát.

### 3.2. Tạo cặp và chấm điểm

Với mỗi bài mốc, loại chính bài đó và ghép với **4.209 ứng viên** còn lại. Tổng cộng có 50 × 4.209 = **210.450 cặp có hướng**, gồm 63.135 cặp Dev và 147.315 cặp Test. Mỗi cặp có sáu trường nhãn, gồm Overall và năm khía cạnh. Overall được chấm riêng dựa trên văn bản gốc. Các khía cạnh dựa chủ yếu vào dữ liệu silver đã rà soát.

**Chấm độc lập.** Worker A và worker B là hai lượt chạy độc lập của **GPT-5.6 Luna**, cùng sử dụng [prompt dành cho worker A/B](../../../../../docs/prompts/exp_b_v2_worker.md). Mỗi worker chấm độc lập sáu tiêu chí cho từng cặp dựa trên ba tệp đính kèm gồm `selected_queries.jsonl`, `validated_silver.jsonl` và `papers.jsonl`.

**Phân xử nhãn.** Hệ thống ghép kết quả A và B theo mã truy vấn và mã ứng viên, giữ các nhãn đồng thuận và chuyển các trường hợp bất đồng cho **GPT-6.0 Luna** phân xử qua API theo [prompt dành cho reviewer](../../../../../docs/prompts/exp_b_v2_reviewer.md). Bản xuất ghi nhận nguồn nhãn `agreement_rule_or_api`. Đây là bộ nhãn tham chiếu có hỗ trợ của mô hình.

| Nhãn | Diễn giải trong đánh giá |
|---|---|
| 3 | Rất liên quan |
| 2 | Liên quan |
| 1 | Liên quan yếu, vẫn đóng góp vào nDCG |
| 0 | Đủ thông tin để đánh giá và được chấm không liên quan |
| null | Không có nhãn dùng được cho tiêu chí này |

**Kiểm tra bằng chứng.** [Đợt rà soát tự động](../../../ground_truth_generation_v2/reviewed/semantic_audit_20261214/summary.json) phân loại 16.761 đơn vị bằng chứng duy nhất. Có 10.347 mục khớp nguyên văn, 721 mục có dấu hiệu được hỗ trợ về ngữ nghĩa, 1.080 mục có khả năng mâu thuẫn và 4.613 mục cần xem xét thêm. [Lượt kiểm tra tiếp theo](../../../ground_truth_generation_v2/reviewed/semantic_audit_20261214/deep_followup/summary.json) còn 3.986 mục chưa phân giải trong nhóm 4.613 mục. Các con số này đếm bằng chứng, không thể suy ra trực tiếp số cặp bị chấm sai. Chương trình xuất giữ bằng chứng để kiểm tra riêng, không đưa chúng vào điểm xếp hạng.

### 3.3. Từ cặp đã chấm đến truy vấn đủ điều kiện

[Chương trình xuất dữ liệu](../../export_reviewed.py) kiểm tra mã bài, tập chia, tính đầy đủ của cặp và miền giá trị nhãn. Ba đầu ra gồm `ground_truth.json` lưu nhãn từng cặp, `evaluation_queries.json` lưu điều kiện đánh giá và `ideal_rankings_top100.json` lưu thứ hạng lý tưởng. Một bài mốc được đánh giá trên một tiêu chí khi có thể xác định tiêu chí đó ở bài mốc, có ứng viên được chấm và có ít nhất một nhãn lớn hơn 0.

| Tiêu chí | Dev hợp lệ / 15 | Test hợp lệ / 35 | Test có nhãn ≥ 2 ở ít nhất một ứng viên | Lý do giảm số truy vấn Test |
|---|---:|---:|---:|---|
| Overall | 14 | 35 | 32 | Đủ 35 bài |
| Problem | 15 | 35 | 30 | Đủ 35 bài |
| Task | 14 | 35 | 31 | Đủ 35 bài |
| Method | 15 | 34 | 30 | 1 bài mốc thiếu thông tin |
| Dataset | 13 | 28 | 16 | 7 bài mốc thiếu thông tin, trong đó 2 bài cũng không có nhãn dương |
| Contribution | 15 | 34 | 27 | 1 bài không có ứng viên đạt nhãn trên 0 |

Như vậy, nhóm BF có **72 lượt đánh giá trên Dev và 166 lượt trên Test**. Một lượt là một cặp bài mốc–khía cạnh. 166 lượt Test đến từ 35 bài mốc, nên các lượt của cùng một bài có thể phụ thuộc nhau.

## 4. Thiết kế thực nghiệm

### 4.1. Biểu diễn và tính điểm

[Mã xếp hạng](../../ranking/run.py) ghép **tiêu đề và tóm tắt** thành văn bản chung của mỗi bài. Gọi G là cosine giữa hai văn bản chung, Fᵢ là cosine giữa hai khía cạnh cùng loại i, và W = Σ wᵢFᵢ. Với BF, t là khía cạnh người đọc chọn. Ba mô hình gồm TF-IDF theo từ đơn, Sentence-BERT (`all-mpnet-base-v2`) và SPECTER2 (`allenai/specter2_base` với adapter `allenai/specter2`).

| Mã | Cách xếp hạng | Điểm |
|---|---|---|
| BO1 | So sánh văn bản chung | G |
| BO2 | Trung bình đều năm khía cạnh | Σ Fᵢ / 5 |
| BO3 | Kết hợp năm khía cạnh theo trọng số | W |
| BO4 | Kết hợp văn bản chung và năm khía cạnh | αG + (1 − α)W |
| BF1 | Dùng lại thứ hạng BO1 và đánh giá theo nhãn của t | G |
| BF3 | Chỉ so sánh khía cạnh mục tiêu | Fₜ |
| BF4 | Kết hợp văn bản chung và khía cạnh mục tiêu | βG + (1 − β)Fₜ |
| BF5 | So sánh khía cạnh t của bài mốc với văn bản chung của ứng viên | Cosine giữa hai biểu diễn này |

Nếu một phía thiếu khía cạnh cần so sánh, BO2–BO4 và BF3–BF4 thay điểm của khía cạnh đó bằng G. BF5 quay về G khi bài mốc thiếu khía cạnh. Quy tắc thay thế này áp dụng khi **xếp hạng**. Nhãn null được xử lý riêng khi **đánh giá**.

### 4.2. Trọng số được chọn trên Dev

Lưới tìm kiếm gồm 1.001 bộ trọng số khía cạnh với bước 0,1. Hệ số α và β chạy từ 0 đến 1 với bước 0,1. BO3 và BO4 tối ưu riêng theo nDCG@10 tổng thể. BF4 tối ưu một β chung theo macro nDCG@10. Các bộ trọng số trong bảng lần lượt ứng với **Problem, Task, Method, Dataset, Contribution** và được ghi theo phần trăm.

| Mô hình | BO3 (%) | BO4 (%) trong phần W | α | β | BO4 Dev | BF4 Dev |
|---|---|---|---:|---:|---:|---:|
| TF-IDF | 20 / 0 / 10 / 60 / 10 | 70 / 30 / 0 / 0 / 0 | 0,7 | 0,7 | 0,3005 | 0,2339 |
| Sentence-BERT | 20 / 20 / 0 / 40 / 20 | 20 / 20 / 20 / 40 / 0 | 0,9 | 0,8 | 0,7082 | 0,5632 |
| SPECTER2 | 30 / 30 / 0 / 20 / 20 | 0 / 40 / 0 / 30 / 30 | 0,8 | 0,8 | 0,5785 | 0,4902 |

Ví dụ, khi tìm bài theo Method bằng Sentence-BERT BF4, điểm xếp hạng gồm 80% độ tương đồng văn bản chung và 20% độ tương đồng Method. Nếu hai điểm lần lượt là 0,50 và 0,95 thì điểm kết hợp là 0,59. Đây là ví dụ minh họa.

### 4.3. Cách đọc các chỉ số

- **nDCG@10** là chỉ số chính. Chương trình bỏ các ứng viên có nhãn null khỏi thứ hạng rồi lấy 10 ứng viên đầu còn lại. Ở vị trí r, nhãn g đóng góp (2ᵍ − 1) / log₂(r + 1). Tổng điểm được chia cho điểm của thứ hạng lý tưởng ở cùng ngưỡng. Nhãn 0 vẫn chiếm một vị trí.
- **P@10, R@100, MAP@10 và MRR@100** dùng ngưỡng liên quan từ 2 trở lên. Chúng lần lượt đo tỷ lệ bài liên quan trong 10 vị trí, tỷ lệ bài liên quan được tìm thấy trong 100 vị trí, độ chính xác trung bình tại các vị trí liên quan và nghịch đảo thứ hạng của bài liên quan đầu tiên. Truy vấn không có nhãn ≥ 2 được bỏ qua với các chỉ số này. Vì vậy, Dataset có 28 truy vấn cho nDCG nhưng chỉ 16 cho các chỉ số nhị phân trên Test.
- **Coverage@10** là tỷ lệ ứng viên có nhãn trong 10 vị trí ban đầu, trước khi loại null. Chỉ số này cho biết mức độ quan sát được của danh sách người dùng thực sự nhìn thấy.
- **Macro** tính trung bình các truy vấn có điểm trong từng khía cạnh rồi lấy trung bình đều năm khía cạnh. Mỗi khía cạnh đóng góp 20% dù số truy vấn khác nhau. Với Sentence-BERT BF4, (0,6048 + 0,6431 + 0,4874 + 0,3769 + 0,6381) / 5 ≈ 0,5501.

## 5. Kết quả của 24 cấu hình

Các bảng giữ dấu chấm thập phân như tệp CSV. Chỉ cột Dev nDCG@10 dùng tập Dev. Các cột còn lại dùng Test. N là số lượt đánh giá đủ điều kiện cho nDCG. Trong các cột điểm xếp hạng, giá trị cao hơn là tốt hơn.

### 5.1 Overall · Test · N = 35

| Mô hình | Mã | Dev nDCG@10 | nDCG@10 | nDCG@100 | MAP@10 | P@10 | R@100 | MRR@100 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tfidf | BO1 | 0.2621 | 0.3687 | 0.3449 | 0.2148 | 0.2781 | 0.3085 | 0.5411 | 0.9771 |
| tfidf | BO2 | 0.2098 | 0.2227 | 0.1919 | 0.1158 | 0.1594 | 0.1609 | 0.3776 | 0.9800 |
| tfidf | BO3 | 0.2782 | 0.3119 | 0.2974 | 0.1904 | 0.2313 | 0.2638 | 0.4864 | 0.9771 |
| tfidf | BO4 | 0.3005 | 0.4058 | 0.3757 | 0.2624 | 0.3187 | 0.3582 | 0.6154 | 0.9857 |
| sentence-bert | BO1 | 0.7014 | 0.6975 | 0.6873 | 0.5774 | 0.5406 | 0.6713 | 0.8646 | 0.9800 |
| sentence-bert | BO2 | 0.5076 | 0.5599 | 0.5873 | 0.3725 | 0.4000 | 0.5700 | 0.7056 | 0.9886 |
| sentence-bert | BO3 | 0.5660 | 0.6212 | 0.6005 | 0.4818 | 0.4813 | 0.5785 | 0.8230 | 0.9886 |
| sentence-bert | BO4 | 0.7082 | 0.6925 | 0.6884 | 0.5668 | 0.5281 | 0.6733 | 0.8424 | 0.9829 |
| specter2 | BO1 | 0.5313 | 0.6463 | 0.6327 | 0.5047 | 0.4875 | 0.6309 | 0.8423 | 0.9800 |
| specter2 | BO2 | 0.4927 | 0.5594 | 0.5611 | 0.4085 | 0.4344 | 0.5732 | 0.6899 | 0.9800 |
| specter2 | BO3 | 0.5019 | 0.5575 | 0.5437 | 0.3718 | 0.4219 | 0.5683 | 0.6947 | 0.9743 |
| specter2 | BO4 | 0.5785 | 0.6475 | 0.6389 | 0.5153 | 0.5125 | 0.6320 | 0.8154 | 0.9857 |

### 5.2 Trung bình năm khía cạnh · 166 lượt Test

| Mô hình | Mã | Dev nDCG@10 | nDCG@10 | nDCG@100 | MAP@10 | P@10 | R@100 | MRR@100 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tfidf | BF1 | 0.2264 | 0.3019 | 0.2938 | 0.1288 | 0.1433 | 0.3095 | 0.3540 | 0.8682 |
| tfidf | BF3 | 0.1581 | 0.2411 | 0.2305 | 0.1008 | 0.1328 | 0.2237 | 0.2992 | 0.5720 |
| tfidf | BF4 | 0.2339 | 0.3611 | 0.3392 | 0.1753 | 0.2019 | 0.3445 | 0.4305 | 0.5623 |
| tfidf | BF5 | 0.1801 | 0.2900 | 0.2832 | 0.1398 | 0.1603 | 0.3216 | 0.3824 | 0.8887 |
| sentence-bert | BF1 | 0.5481 | 0.5283 | 0.5659 | 0.3081 | 0.2556 | 0.6192 | 0.6353 | 0.8485 |
| sentence-bert | BF3 | 0.3729 | 0.3900 | 0.4004 | 0.2083 | 0.2211 | 0.4587 | 0.5012 | 0.7381 |
| sentence-bert | BF4 | 0.5632 | 0.5501 | 0.5857 | 0.3210 | 0.2844 | 0.6457 | 0.6311 | 0.7746 |
| sentence-bert | BF5 | 0.4708 | 0.4378 | 0.4542 | 0.2208 | 0.2301 | 0.4863 | 0.4878 | 0.8651 |
| specter2 | BF1 | 0.4717 | 0.5132 | 0.5306 | 0.2830 | 0.2572 | 0.5747 | 0.6088 | 0.8421 |
| specter2 | BF3 | 0.2799 | 0.3234 | 0.3360 | 0.1418 | 0.1693 | 0.3680 | 0.4087 | 0.9486 |
| specter2 | BF4 | 0.4902 | 0.5192 | 0.5422 | 0.2751 | 0.2700 | 0.6009 | 0.5924 | 0.8249 |
| specter2 | BF5 | 0.3626 | 0.3695 | 0.4084 | 0.1518 | 0.1754 | 0.4247 | 0.4306 | 0.8244 |

### 5.3 Problem · Test · N = 35

| Mô hình | Mã | Dev nDCG@10 | nDCG@10 | nDCG@100 | MAP@10 | P@10 | R@100 | MRR@100 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tfidf | BF1 | 0.2194 | 0.3508 | 0.3306 | 0.1728 | 0.2267 | 0.3035 | 0.5386 | 0.9943 |
| tfidf | BF3 | 0.1570 | 0.2558 | 0.2444 | 0.1519 | 0.1800 | 0.2111 | 0.4112 | 0.7400 |
| tfidf | BF4 | 0.2275 | 0.3966 | 0.3723 | 0.2211 | 0.2900 | 0.3452 | 0.5461 | 0.9514 |
| tfidf | BF5 | 0.1478 | 0.3257 | 0.3116 | 0.1768 | 0.2200 | 0.2922 | 0.4609 | 0.9914 |
| sentence-bert | BF1 | 0.5744 | 0.5921 | 0.6361 | 0.3833 | 0.3933 | 0.6443 | 0.7963 | 0.9829 |
| sentence-bert | BF3 | 0.3203 | 0.4301 | 0.4251 | 0.2621 | 0.2867 | 0.3646 | 0.6116 | 0.9343 |
| sentence-bert | BF4 | 0.5813 | 0.6048 | 0.6464 | 0.4006 | 0.4100 | 0.6495 | 0.7885 | 0.9743 |
| sentence-bert | BF5 | 0.4521 | 0.4805 | 0.4914 | 0.2971 | 0.3233 | 0.4315 | 0.5712 | 0.9914 |
| specter2 | BF1 | 0.4969 | 0.5800 | 0.6014 | 0.3728 | 0.3900 | 0.6248 | 0.8095 | 0.9743 |
| specter2 | BF3 | 0.2535 | 0.3406 | 0.3504 | 0.1949 | 0.2067 | 0.3703 | 0.5167 | 0.9857 |
| specter2 | BF4 | 0.4866 | 0.5896 | 0.6041 | 0.3803 | 0.4167 | 0.6209 | 0.8078 | 0.9714 |
| specter2 | BF5 | 0.3345 | 0.4305 | 0.4535 | 0.2210 | 0.2500 | 0.4573 | 0.5361 | 0.9943 |

### 5.4 Task · Test · N = 35

| Mô hình | Mã | Dev nDCG@10 | nDCG@10 | nDCG@100 | MAP@10 | P@10 | R@100 | MRR@100 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tfidf | BF1 | 0.2533 | 0.3295 | 0.3282 | 0.1468 | 0.2065 | 0.3550 | 0.4676 | 0.9429 |
| tfidf | BF3 | 0.1296 | 0.1741 | 0.1871 | 0.0840 | 0.1355 | 0.1399 | 0.2599 | 0.5371 |
| tfidf | BF4 | 0.2215 | 0.3623 | 0.3412 | 0.1835 | 0.2645 | 0.3359 | 0.4962 | 0.5600 |
| tfidf | BF5 | 0.1821 | 0.2829 | 0.2795 | 0.1261 | 0.2032 | 0.2805 | 0.4124 | 0.9229 |
| sentence-bert | BF1 | 0.5781 | 0.6243 | 0.6444 | 0.4408 | 0.3742 | 0.6554 | 0.7901 | 0.9114 |
| sentence-bert | BF3 | 0.4320 | 0.4586 | 0.4646 | 0.2838 | 0.3097 | 0.5518 | 0.6566 | 0.7286 |
| sentence-bert | BF4 | 0.6058 | 0.6431 | 0.6561 | 0.4795 | 0.4129 | 0.6684 | 0.8116 | 0.8657 |
| sentence-bert | BF5 | 0.5282 | 0.5129 | 0.5371 | 0.2665 | 0.3258 | 0.5646 | 0.5748 | 0.9229 |
| specter2 | BF1 | 0.5358 | 0.5894 | 0.6086 | 0.3995 | 0.3774 | 0.6289 | 0.7428 | 0.8971 |
| specter2 | BF3 | 0.3646 | 0.4027 | 0.4291 | 0.2213 | 0.2516 | 0.4918 | 0.5823 | 0.9600 |
| specter2 | BF4 | 0.5587 | 0.6014 | 0.6221 | 0.3865 | 0.3839 | 0.6389 | 0.7406 | 0.8857 |
| specter2 | BF5 | 0.4465 | 0.4603 | 0.5064 | 0.2233 | 0.2581 | 0.5140 | 0.6010 | 0.8857 |

### 5.5 Method · Test · N = 34

| Mô hình | Mã | Dev nDCG@10 | nDCG@10 | nDCG@100 | MAP@10 | P@10 | R@100 | MRR@100 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tfidf | BF1 | 0.2157 | 0.2790 | 0.2682 | 0.1524 | 0.1533 | 0.2799 | 0.3475 | 0.9559 |
| tfidf | BF3 | 0.2078 | 0.2629 | 0.2311 | 0.1516 | 0.1900 | 0.2332 | 0.4651 | 0.5912 |
| tfidf | BF4 | 0.2448 | 0.3581 | 0.3276 | 0.2399 | 0.2400 | 0.3491 | 0.4916 | 0.5412 |
| tfidf | BF5 | 0.1835 | 0.3050 | 0.2926 | 0.1998 | 0.2100 | 0.3114 | 0.5041 | 0.9412 |
| sentence-bert | BF1 | 0.4700 | 0.4552 | 0.4837 | 0.2723 | 0.2367 | 0.5220 | 0.6298 | 0.9176 |
| sentence-bert | BF3 | 0.4119 | 0.3823 | 0.3910 | 0.2480 | 0.2767 | 0.4459 | 0.5353 | 0.7118 |
| sentence-bert | BF4 | 0.4926 | 0.4874 | 0.5151 | 0.2975 | 0.2767 | 0.5929 | 0.6459 | 0.8147 |
| sentence-bert | BF5 | 0.4506 | 0.4207 | 0.4283 | 0.2640 | 0.2467 | 0.4756 | 0.5826 | 0.9265 |
| specter2 | BF1 | 0.3846 | 0.4146 | 0.4266 | 0.2256 | 0.2000 | 0.4300 | 0.5517 | 0.9294 |
| specter2 | BF3 | 0.2334 | 0.3072 | 0.3147 | 0.1524 | 0.2167 | 0.2994 | 0.3844 | 0.9588 |
| specter2 | BF4 | 0.3924 | 0.4229 | 0.4456 | 0.2116 | 0.2233 | 0.4614 | 0.4883 | 0.8912 |
| specter2 | BF5 | 0.3019 | 0.3321 | 0.3488 | 0.1609 | 0.1567 | 0.3494 | 0.4867 | 0.8735 |

### 5.6 Dataset · Test · N = 28

| Mô hình | Mã | Dev nDCG@10 | nDCG@10 | nDCG@100 | MAP@10 | P@10 | R@100 | MRR@100 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tfidf | BF1 | 0.1842 | 0.2164 | 0.2302 | 0.0768 | 0.0375 | 0.2301 | 0.1318 | 0.4893 |
| tfidf | BF3 | 0.2415 | 0.3689 | 0.3289 | 0.1044 | 0.1250 | 0.3369 | 0.2806 | 0.4857 |
| tfidf | BF4 | 0.2706 | 0.3700 | 0.3503 | 0.1396 | 0.1188 | 0.3020 | 0.3307 | 0.1679 |
| tfidf | BF5 | 0.2361 | 0.2925 | 0.2921 | 0.1425 | 0.1125 | 0.4168 | 0.3427 | 0.6143 |
| sentence-bert | BF1 | 0.5087 | 0.3463 | 0.4490 | 0.1132 | 0.0813 | 0.5514 | 0.2954 | 0.5071 |
| sentence-bert | BF3 | 0.3047 | 0.3659 | 0.4017 | 0.1467 | 0.1438 | 0.4554 | 0.3737 | 0.4893 |
| sentence-bert | BF4 | 0.5234 | 0.3769 | 0.4838 | 0.1198 | 0.1188 | 0.5876 | 0.3089 | 0.3214 |
| sentence-bert | BF5 | 0.4310 | 0.3502 | 0.3870 | 0.1304 | 0.1250 | 0.4279 | 0.3234 | 0.5464 |
| specter2 | BF1 | 0.4163 | 0.3771 | 0.4343 | 0.1196 | 0.1000 | 0.5244 | 0.3204 | 0.4893 |
| specter2 | BF3 | 0.2680 | 0.3151 | 0.3271 | 0.0872 | 0.1125 | 0.3641 | 0.3032 | 0.8679 |
| specter2 | BF4 | 0.4734 | 0.3920 | 0.4548 | 0.1306 | 0.1187 | 0.5419 | 0.3198 | 0.4643 |
| specter2 | BF5 | 0.3348 | 0.3085 | 0.3642 | 0.0901 | 0.1125 | 0.3712 | 0.3020 | 0.5036 |

### 5.7 Contribution · Test · N = 34

| Mô hình | Mã | Dev nDCG@10 | nDCG@10 | nDCG@100 | MAP@10 | P@10 | R@100 | MRR@100 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tfidf | BF1 | 0.2594 | 0.3340 | 0.3120 | 0.0951 | 0.0926 | 0.3792 | 0.2846 | 0.9588 |
| tfidf | BF3 | 0.0546 | 0.1437 | 0.1611 | 0.0120 | 0.0333 | 0.1972 | 0.0794 | 0.5059 |
| tfidf | BF4 | 0.2050 | 0.3182 | 0.3049 | 0.0926 | 0.0963 | 0.3903 | 0.2878 | 0.5912 |
| tfidf | BF5 | 0.1512 | 0.2440 | 0.2402 | 0.0539 | 0.0556 | 0.3071 | 0.1922 | 0.9735 |
| sentence-bert | BF1 | 0.6092 | 0.6234 | 0.6164 | 0.3308 | 0.1926 | 0.7229 | 0.6650 | 0.9235 |
| sentence-bert | BF3 | 0.3955 | 0.3132 | 0.3194 | 0.1007 | 0.0889 | 0.4757 | 0.3285 | 0.8265 |
| sentence-bert | BF4 | 0.6130 | 0.6381 | 0.6271 | 0.3074 | 0.2037 | 0.7302 | 0.6006 | 0.8971 |
| sentence-bert | BF5 | 0.4922 | 0.4246 | 0.4274 | 0.1463 | 0.1296 | 0.5319 | 0.3870 | 0.9382 |
| specter2 | BF1 | 0.5249 | 0.6052 | 0.5819 | 0.2973 | 0.2185 | 0.6653 | 0.6198 | 0.9206 |
| specter2 | BF3 | 0.2801 | 0.2513 | 0.2587 | 0.0530 | 0.0593 | 0.3145 | 0.2568 | 0.9706 |
| specter2 | BF4 | 0.5400 | 0.5904 | 0.5843 | 0.2665 | 0.2074 | 0.7416 | 0.6057 | 0.9118 |
| specter2 | BF5 | 0.3954 | 0.3164 | 0.3689 | 0.0640 | 0.1000 | 0.4313 | 0.2272 | 0.8647 |

## 6. Kiểm định chênh lệch nDCG@10 trên Test

Paired bootstrap 2.000 lần với seed 42 theo 35 bài truy vấn, giữ các khía cạnh của cùng một bài trong cùng mẫu. Khoảng tin cậy 95% được tính riêng cho từng so sánh.

| Mô hình | So sánh | Chênh lệch | Cận dưới | Cận trên |
| --- | ---: | ---: | ---: | ---: |
| tfidf | BF4 − BF1 | +0.0591 | +0.0308 | +0.0873 |
| tfidf | BO4 − BO1 | +0.0371 | -0.0159 | +0.0882 |
| sentence-bert | BF4 − BF1 | +0.0218 | +0.0100 | +0.0336 |
| sentence-bert | BO4 − BO1 | -0.0049 | -0.0160 | +0.0043 |
| specter2 | BF4 − BF1 | +0.0060 | -0.0067 | +0.0196 |
| specter2 | BO4 − BO1 | +0.0012 | -0.0131 | +0.0151 |

## 7. Phân tích độ nhạy khi bỏ Dataset

Dataset có tỷ lệ thiếu thông tin cao nhất. Để kiểm tra mức phụ thuộc vào khía cạnh này, bảng dưới lấy trung bình đều Problem, Task, Method và Contribution từ điểm Test chưa làm tròn. Trọng số vẫn giữ nguyên như khi chọn trên Dev với năm khía cạnh.

| Mô hình | BF1 | BF3 | BF4 | BF5 |
|---|---:|---:|---:|---:|
| TF-IDF | 0.3233 | 0.2091 | **0.3588** | 0.2894 |
| Sentence-BERT | 0.5737 | 0.3960 | **0.5933** | 0.4597 |
| SPECTER2 | 0.5473 | 0.3254 | **0.5511** | 0.3848 |

BF4 vẫn đứng đầu trên cả ba mô hình. Với TF-IDF, chênh lệch BF4 − BF1 giảm từ 0,0591 xuống khoảng 0,0355. Dataset đóng góp đáng kể vào mức tăng của TF-IDF. Kết quả bốn khía cạnh là phân tích bổ sung, chưa có kiểm định bootstrap riêng.

## 8. Thảo luận và kết luận

**Gợi ý tổng thể.** Trên Dev, BO4 dẫn đầu cả ba mô hình. Trên Test, BO4 tăng 0,0371 với TF-IDF, giảm 0,0049 với Sentence-BERT và tăng 0,0012 với SPECTER2 so với BO1. Cả ba khoảng tin cậy đều chứa 0. Nếu triển khai theo đúng lựa chọn Dev, Sentence-BERT BO4 đạt 0,6925. Mốc 0,6975 của BO1 là kết quả cao nhất quan sát được sau khi xem Test.

**Gợi ý theo khía cạnh.** Thứ tự macro nDCG@10 là BF4 > BF1 > BF5 > BF3 trên cả ba mô hình. So với BF1, BF4 tăng tương đối 19,58% ở TF-IDF, 4,13% ở Sentence-BERT và 1,17% ở SPECTER2. Với SPECTER2, BF4 có macro MAP@10 và MRR@100 thấp hơn BF1. Việc chọn cấu hình vì thế phụ thuộc vào ưu tiên chất lượng cả danh sách hay vị trí bài liên quan đầu tiên.

**Giới hạn.** Chỉ có 35 bài mốc Test. Việc chọn ban đầu yêu cầu đủ năm trường và ưu tiên sự đa dạng nên kết quả có thể khác khi người dùng cung cấp bài ít thông tin. Với Dataset, Coverage@10 của BF4 lần lượt là 16,79%, 32,14% và 46,43% cho TF-IDF, Sentence-BERT và SPECTER2. Khi bỏ qua nhãn null, một ứng viên ngoài 10 vị trí ban đầu có thể được tính vào nDCG@10. Do đó cần đọc điểm Dataset cùng độ phủ. Các khoảng tin cậy ở phần 6 so sánh phương pháp trong cùng mô hình, chưa kiểm định chênh lệch giữa các mô hình.

**Kết luận.** Với nhu cầu tìm bài theo một khía cạnh, Sentence-BERT BF4 là lựa chọn có cơ sở tốt nhất trong lần chạy này. BF4 đứng đầu theo macro nDCG@10, cải thiện trên cả năm khía cạnh so với BF1 và vẫn dẫn đầu khi bỏ Dataset. Với gợi ý tổng thể, chưa đủ bằng chứng để khẳng định BO4 cải thiện so với BO1. Bước đánh giá tiếp theo nên ưu tiên rà soát nhãn còn thiếu ở đầu danh sách và mở rộng số bài mốc.

## 9. Đối chiếu và tái lập

[Hướng dẫn chạy](../../README.md) mô tả cách xuất dữ liệu và chạy xếp hạng. Để kiểm tra số liệu, dùng [CSV tổng hợp](ExpB_20261214.csv) với các khóa `model`, `method`, `split` và `target`. Tệp có 168 dòng dữ liệu, gồm 3 mô hình × 2 tập × (4 dòng BO + 4 phương pháp BF × 6 dòng gồm 5 khía cạnh và macro).

Để chạy lại đúng phiên bản này, cần có bản dữ liệu đã khóa tại `multifacet_v1/releases/reviewed_20261214/` cùng `papers.jsonl` và `validated_silver.jsonl` khớp mã SHA-256. Các tệp cấu hình, kết quả từng truy vấn và kiểm định nằm trong `run_001/<mô hình>/` trên máy chạy. Bộ release và thư mục chạy được giữ cục bộ, nên chỉ tải CSV từ GitHub sẽ không đủ để tái lập toàn bộ quá trình.
