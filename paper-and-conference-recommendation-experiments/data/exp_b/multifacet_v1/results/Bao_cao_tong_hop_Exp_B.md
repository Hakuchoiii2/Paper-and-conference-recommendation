# Exp B · Từ trích xuất khía cạnh đến xếp hạng bài báo

**LLM trích xuất chính xác hơn có giúp người đọc tìm được bài liên quan hơn?** Trong năm LLM, điểm F1 cao có xu hướng đi cùng điểm tìm kiếm theo khía cạnh cao hơn. Với tìm kiếm tổng thể, mối liên hệ yếu hơn. Chưa đủ bằng chứng để dùng F1 thay cho đánh giá xếp hạng. Mục 4 đối chiếu trực tiếp Exp A và Exp B.

**Câu hỏi bổ trợ.** Khi giữ cố định cách xếp hạng, việc đổi LLM trích xuất các khía cạnh của bài báo làm thay đổi chất lượng gợi ý đến mức nào?

**Trả lời ngắn.** Đổi LLM có thể làm thay đổi những bài được gợi ý, dù điểm trung bình của năm LLM khá gần nhau. Với Sentence-BERT, hai LLM bất kỳ có trung bình 9,42 bài chung trong top 10 khi tìm bài liên quan tổng thể, nhưng chỉ 7,91 bài chung khi tìm theo đóng góp nghiên cứu. Khi hệ thống dựa nhiều hơn vào thông tin do LLM trích xuất, chênh lệch điểm giữa các LLM thường tăng.

**Vì sao cần hai giai đoạn?** Trước khi hỏi nên dùng LLM nào, cần biết việc đưa thông tin từng khía cạnh vào xếp hạng có giúp ích không. Stage 1 kiểm tra điều đó với dữ liệu đã có người bổ sung. Stage 2 giữ nguyên cách tính điểm để quan sát điều gì thay đổi khi dùng từng LLM. Cuối cùng, thí nghiệm độ nhạy kiểm tra liệu trọng số dành cho tiêu đề và tóm tắt có làm giảm khác biệt giữa các LLM hay không.

## 1. Thiết kế và dữ liệu

- **Stage 1** dùng Validated Silver đã được con người kiểm duyệt và bổ sung để so sánh các phương pháp, chọn trọng số trên DEV rồi khóa cấu hình.
- **Stage 2** lần lượt thay facet của cả bài mốc và ứng viên bằng đầu ra của cùng một trong năm LLM. Giữ nguyên encoder, trọng số và cách xử lý thông tin thiếu. So sánh chính là giữa năm LLM. Silver là mốc tham chiếu.
- **Phân tích độ nhạy** thay đổi phần trọng số dành cho tiêu đề và tóm tắt, gọi tắt là Full. Kết quả trên TEST dùng để giải thích hành vi của hệ thống. Cấu hình chính thức vẫn là cấu hình đã khóa trên DEV.

Release `reviewed_20261214` gồm 4.210 bài và 50 bài mốc. Mỗi bài mốc có 4.209 ứng viên. Tập TEST có 35 bài mốc, tạo 201 truy vấn đủ điều kiện gồm 35 Overall, 35 Problem, 35 Task, 34 Method, 28 Dataset và 34 Contribution. Nhãn liên quan đã review được giữ cố định. Khi chấm điểm, ứng viên có nhãn null ở mục tiêu đang xét được loại khỏi danh sách chấm.

**Cách đọc điểm.** nDCG@10 đánh giá mức độ liên quan của các bài ở đầu danh sách. Đưa một bài rất liên quan lên vị trí thứ nhất có giá trị hơn đưa nó lên vị trí thứ mười. Điểm càng cao càng tốt. Chênh lệch 0,01 là một khoảng cách trên thang nDCG, không có nghĩa là tìm thêm được 1% số bài liên quan.

**Hai nhu cầu tìm kiếm.** Giả sử bài mốc dùng Transformer để dịch máy. Với BO, người đọc muốn tìm bài gần với nghiên cứu đó nói chung. Với BF theo Method, một bài dùng Transformer cho tác vụ khác vẫn có thể hữu ích. Với BF theo Task, một bài dịch máy dùng phương pháp khác lại có thể phù hợp hơn. Vì tiêu chí liên quan khác nhau, ta so BO4 với BO1 và BF4 với BF1 trong từng bài toán. Điểm BF tổng hợp là trung bình đều của năm điểm khía cạnh. Mọi chênh lệch được tính trước khi làm tròn. SBERT là Sentence-BERT.

## 2. Stage 1 · Giá trị của thông tin khía cạnh

BO1 và BF1 chỉ dùng Full. BO2 lấy trung bình đều năm điểm facet, BO3 dùng trọng số học trên DEV. BF3 so sánh cùng facet mục tiêu, BF5 so sánh facet của bài mốc với Full của ứng viên. Stage 2 tiếp tục sử dụng hai phương pháp kết hợp dưới đây.

- **BO4** = α × Full + (1 − α) × tổng điểm facet có trọng số.
- **BF4** = β × Full + (1 − β) × điểm facet mục tiêu.

Các điểm thành phần là độ tương đồng cosine. Với BO4 và BF4, khi một phía thiếu facet, điểm Full thay cho điểm facet đó.

### Kết quả TEST trên Validated Silver

| Encoder | BO1 | BO2 | BO3 | BO4 | BF1 | BF3 | BF4 | BF5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SBERT | 0.6975 | 0.5599 | 0.6212 | 0.6925 | 0.5283 | 0.3900 | 0.5501 | 0.4378 |
| SPECTER2 | 0.6463 | 0.5594 | 0.5575 | 0.6475 | 0.5132 | 0.3234 | 0.5192 | 0.3695 |
| TF-IDF | 0.3687 | 0.2227 | 0.3119 | 0.4058 | 0.3019 | 0.2411 | 0.3611 | 0.2900 |

**Khi người đọc chưa chỉ định khía cạnh.** Với SBERT, chỉ dùng tiêu đề và tóm tắt đã đạt 0,6975. Thêm facet theo BO4 làm điểm giảm 0,0050. Với TF-IDF, cùng phép so sánh lại cho mức tăng 0,0371. Vậy lợi ích của facet phụ thuộc vào cách biểu diễn văn bản. Ta vẫn chọn BO4 để nghiên cứu tác động của LLM vì BO1 với SBERT không đọc bất kỳ facet nào. Nếu dùng BO1, thay LLM sẽ cho cùng kết quả theo thiết kế.

**Xếp hạng theo khía cạnh.** BF4 dẫn đầu với cả ba encoder. Mức tăng BF4 so với BF1 và khoảng bootstrap 95% lần lượt là +0,0218 [0,0100, 0,0336] với SBERT, +0,0591 [0,0308, 0,0873] với TF-IDF và +0,0060 [−0,0067, 0,0196] với SPECTER2. Bằng chứng về lợi ích của facet mục tiêu rõ hơn ở hai encoder đầu.

**Điều Stage 1 cho phép kết luận.** Với SBERT, chỉ so sánh facet mục tiêu (BF3) đạt 0,3900, thấp hơn chỉ dùng Full (BF1, 0,5283). Kết hợp cả hai (BF4) đạt 0,5501. Một cách giải thích là tiêu đề và tóm tắt giữ ngữ cảnh chung, còn facet giúp ưu tiên đúng yêu cầu của người đọc. Kết quả ủng hộ việc kết hợp hai nguồn tín hiệu khi có yêu cầu cụ thể, nhưng chưa cho thấy facet luôn cải thiện xếp hạng tổng thể.

### Trọng số khóa trên DEV

| Encoder | α của BO4 | β của BF4 | Problem | Task | Method | Dataset | Contribution |
|---|---:|---:|---:|---:|---:|---:|---:|
| SBERT | 90% | 80% | 20% | 20% | 20% | 40% | 0% |
| SPECTER2 | 80% | 80% | 0% | 40% | 0% | 30% | 30% |
| TF-IDF | 70% | 70% | 70% | 30% | 0% | 0% | 0% |

Năm cột cuối là tỷ lệ bên trong phần facet của BO4. Ví dụ Dataset chiếm 40% của phần 10% còn lại với SBERT, tức 4% tổng điểm khi cả hai phía có Dataset.

## 3. Stage 2 · Đổi extractor có làm đổi kết quả?

### 3.1. Đổi LLM làm điểm trung bình thay đổi bao nhiêu?

Đọc theo từng cột. Dòng cuối lấy điểm cao nhất trừ điểm thấp nhất trong năm LLM. Silver đứng riêng vì chênh lệch giữa dữ liệu có người bổ sung và dữ liệu tự động trả lời một câu hỏi khác. Ví dụ, với SBERT BF4, khoảng cách giữa Gemma9B và Llama8B là 0,0064, trong khi riêng khoảng cách giữa Silver và Gemma9B đã là 0,0124.

| Nguồn | SBERT BO4 | SBERT BF4 | SPECTER2 BO4 | SPECTER2 BF4 | TF-IDF BO4 | TF-IDF BF4 |
|---|---:|---:|---:|---:|---:|---:|
| silver | 0.6925 | 0.5501 | 0.6475 | 0.5192 | 0.4058 | 0.3611 |
| Gemma9B | 0.7006 | 0.5376 | 0.6473 | 0.5191 | 0.3861 | 0.3172 |
| Llama8B | 0.7001 | 0.5312 | 0.6485 | 0.5163 | 0.3703 | 0.3118 |
| Qwen14B | 0.7000 | 0.5338 | 0.6428 | 0.5191 | 0.3783 | 0.3141 |
| Qwen4B | 0.7011 | 0.5355 | 0.6439 | 0.5145 | 0.3680 | 0.3148 |
| Qwen8B | 0.7022 | 0.5364 | 0.6427 | 0.5198 | 0.3661 | 0.3146 |
| Max − Min của 5 LLM | 0.0023 | 0.0064 | 0.0058 | 0.0053 | 0.0200 | 0.0054 |

SBERT kết hợp Qwen8B có điểm BO4 cao nhất (0,7022), còn Gemma9B đứng đầu nhóm LLM về BF4 (0,5376). Khoảng bootstrap 95% cho chênh lệch giữa hai LLM dẫn đầu lần lượt là [−0,0065, 0,0098] và [−0,0066, 0,0090]. Cả sáu so sánh hai nguồn đứng đầu đều có khoảng chứa 0. Chưa có cơ sở chọn một LLM thắng nhất quán hoặc khẳng định cả năm tương đương.

### 3.2. Điểm gần nhau thì người đọc có nhận cùng danh sách không?

Để kiểm tra, với mỗi truy vấn TEST, ta lấy danh sách 10 bài đầu của từng LLM ở cấu hình SBERT gốc và đếm số mã bài xuất hiện ở cả hai danh sách cho từng cặp LLM. Năm LLM tạo 10 cặp. Phép đo này bỏ qua thứ tự và dùng danh sách thực tế trước khi lọc nhãn null.

| Mục tiêu | Số bài chung trung bình trên 10 | Số lần trùng đủ 10 bài / số so sánh |
|---|---:|---:|
| Tổng thể | 9,42 | 187/350 |
| Problem | 8,88 | 156/350 |
| Task | 8,16 | 34/350 |
| Method | 8,14 | 38/340 |
| Dataset | 9,78 | 249/280 |
| Contribution | 7,91 | 29/340 |

Với Contribution, đổi LLM thay khoảng hai bài trong top 10 trung bình. Nếu bài mới và bài cũ có mức liên quan tương tự thì nDCG có thể ít thay đổi. Ngược lại, hai danh sách trùng đủ 10 bài vẫn có thể khác điểm nếu thứ tự khác nhau. Vì vậy, cần phân biệt **độ ổn định của chất lượng** với **độ ổn định của danh sách**.

### 3.3. Khía cạnh nào nhạy nhất về điểm nDCG?

Khoảng cách nDCG@10 giữa LLM cao nhất và thấp nhất theo từng facet, không tính Silver.

| Facet | SBERT | SPECTER2 | TF-IDF | Trung bình |
|---|---:|---:|---:|---:|
| Problem | 0.0215 | 0.0195 | 0.0270 | 0.0227 |
| Task | 0.0156 | 0.0281 | 0.0382 | 0.0273 |
| Method | 0.0110 | 0.0057 | 0.0288 | 0.0152 |
| Dataset | 0.0016 | 0.0124 | 0.0090 | 0.0076 |
| Contribution | 0.0120 | 0.0222 | 0.0306 | 0.0216 |

Task dao động nhiều nhất khi tính trung bình ba encoder. Riêng SBERT, Problem nhạy nhất. Dataset dao động ít nhất, nhưng cần xét tỷ lệ dùng Full thay thế trước khi diễn giải.

### 3.4. Vì sao tỷ lệ fallback khác nhau mà điểm vẫn gần nhau?

Cờ `fallback_used` ở bước trích xuất cho biết một bản ghi đã dùng cơ chế dự phòng. Bản ghi đó vẫn có thể có facet. Các cột phần trăm bên dưới đo một hiện tượng khác, là tỷ lệ cặp phải dùng Full khi xếp hạng BF4 với hai encoder dense.

| Nguồn | Bài có cờ / 4.210 | Problem | Task | Method | Dataset | Contribution | Mốc thiếu Dataset / 28 |
|---|---:|---:|---:|---:|---:|---:|---:|
| silver | — | 0.64% | 6.13% | 6.25% | 48.13% | 4.11% | 0 |
| Gemma9B | 12 | 65.04% | 2.93% | 6.71% | 97.11% | 10.27% | 24 |
| Llama8B | 334 | 55.02% | 0.76% | 4.81% | 95.18% | 4.97% | 22 |
| Qwen14B | 42 | 64.04% | 3.78% | 6.01% | 97.57% | 7.07% | 24 |
| Qwen4B | 250 | 66.56% | 0.97% | 8.41% | 97.94% | 4.26% | 24 |
| Qwen8B | 216 | 62.94% | 0.02% | 0.90% | 93.57% | 0.38% | 21 |

**Vì sao Dataset có vẻ ổn định?** Với Gemma9B, chỉ 12/4.210 bài có cờ dự phòng khi trích xuất. Tuy vậy, 24/28 bài mốc đủ điều kiện đánh giá Dataset lại không có mô tả Dataset. Hai con số cùng đúng vì một LLM có thể xử lý xong văn bản và trả về trạng thái không đề cập bộ dữ liệu.

Lấy BF4 của SBERT làm ví dụ. Khi cả hai bài có Dataset, điểm bằng 80% điểm Full cộng 20% điểm Dataset. Khi bài mốc thiếu Dataset, hệ thống thay điểm Dataset bằng chính điểm Full. Khi đó **80% Full + 20% Full = 100% Full** cho cả 4.209 ứng viên. Nếu hai LLM cùng thiếu Dataset ở bài mốc đó, SBERT cho cùng thứ hạng dù đầu ra ở các ứng viên khác nhau. Điều này giúp giải thích vì sao 249/280 so sánh Dataset trùng đủ 10 bài. Chênh lệch nhỏ ở đây không đủ để đánh giá khả năng trích xuất Dataset.

**Vì sao độ phủ chưa giải thích hết kết quả?** Ở Problem, Llama8B ít phải dùng Full thay thế hơn Qwen8B (55,02% so với 62,94%) nhưng điểm SBERT thấp hơn (0,5723 so với 0,5937). Có văn bản chỉ cho phép hệ thống tính điểm facet. Muốn biết văn bản đó có phân biệt được ứng viên liên quan hay không, cần đánh giá nội dung trích xuất và các cặp bị xếp sai. Thí nghiệm hiện tại thay cả hai phía nên chưa tách được ảnh hưởng riêng của bài mốc và ứng viên.

## 4. Từ Exp A đến Exp B · F1 cao có dự báo được thứ hạng tốt hơn?

### 4.1. So sánh trên cùng năm LLM

Exp A đo mức khớp giữa các ý được trích xuất và nhãn chuẩn trên 60 bài TEST. Precision cho biết bao nhiêu ý trích ra được chấp nhận, recall cho biết bao nhiêu ý chuẩn được tìm thấy. Micro-F1 gộp số ý đúng, dư và thiếu trước khi tính F1. Macro-F1 cho mỗi khía cạnh cùng trọng số. Exp B đo chất lượng của danh sáctâh gợi ý trên 35 bài mốc TEST khác. Vì vậy, câu hỏi ở đây là liệu **thứ tự năm LLM** trên hai nhiệm vụ có giống nhau.

| LLM theo micro-F1 giảm dần | Precision | Recall | Micro-F1 | Macro-F1 | SBERT BO4 | SBERT BF4 |
|---|---:|---:|---:|---:|---:|---:|
| Gemma9B | 0.6745 | 0.6892 | 0.6818 | 0.7039 | 0.7006 | 0.5376 |
| Qwen8B | 0.6317 | 0.7072 | 0.6673 | 0.6767 | 0.7022 | 0.5364 |
| Llama8B | 0.6351 | 0.6554 | 0.6451 | 0.6528 | 0.7001 | 0.5312 |
| Qwen14B | 0.6121 | 0.6633 | 0.6367 | 0.6562 | 0.7000 | 0.5338 |
| Qwen4B | 0.5932 | 0.6275 | 0.6099 | 0.6293 | 0.7011 | 0.5355 |

Gemma9B đứng đầu Exp A và SBERT BF4. Nhưng Qwen4B đứng cuối về micro-F1 lại đứng thứ hai về SBERT BO4. Hai ví dụ này cho thấy vì sao cần xét cả năm model thay vì chỉ đối chiếu model thắng.

**Cách đọc bảng.** Spearman ρ bằng +1 khi thứ tự năm LLM giống hệt nhau, bằng −1 khi đảo ngược. Gần 0 nghĩa là không có xu hướng thứ hạng rõ ràng. ρ đo thứ tự, không cho biết mức tăng nDCG. Ví dụ Gemma9B và Qwen8B đứng đúng thứ tự F1 ở SBERT BF4 nhưng chỉ cách nhau 0,0012 điểm.

| Encoder | Micro-F1 với BO4 (ρ) | p | Micro-F1 với BF4 (ρ) | p | Macro-F1 với BF4 (ρ) |
|---|---:|---:|---:|---:|---:|
| SBERT | 0.20 | 0.783 | 0.60 | 0.350 | 0.70 |
| SPECTER2 | 0.10 | 0.950 | 0.50 | 0.450 | 0.70 |
| TF-IDF | 0.30 | 0.683 | 0.30 | 0.683 | 0.40 |

Với hai encoder dense, thứ tự F1 giống thứ tự BF4 hơn BO4. Một lý do có thể là BF4 sử dụng đúng khía cạnh người đọc yêu cầu, còn BO4 chỉ dùng một số khía cạnh. Chẳng hạn Contribution được tính trong F1 nhưng có trọng số 0 ở SBERT BO4. Cải thiện riêng trường này không làm đổi điểm BO4 của SBERT. Với TF-IDF, hai hệ số micro-F1 bằng nhau.

**Giới hạn suy luận.** Mỗi hệ số chỉ có 5 quan sát, mỗi LLM đóng góp một điểm. Giá trị p hai phía tính trên toàn bộ 120 hoán vị thứ tự điểm ranking, lấy hạng trung bình khi đồng điểm. Không có so sánh micro-F1 nào ở bảng trên đạt p < 0,05. Xu hướng quan sát được chưa đủ để khẳng định F1 cao sẽ làm tăng nDCG, cũng chưa đủ để loại trừ mối liên hệ.

### 4.2. Mối liên hệ có giống nhau giữa các khía cạnh?

Mỗi ô ghép F1 của đúng khía cạnh trong Exp A với nDCG@10 BF4 của chính khía cạnh đó trong Exp B. Đây là phép đo khác với mục 3.3, nơi ta chỉ đo khoảng cách điểm.

| F1 theo khía cạnh so với BF4 | SBERT | SPECTER2 | TF-IDF |
|---|---:|---:|---:|
| Problem | 0.50 | −0.90 | 0.40 |
| Task | 0.30 | 0.90 | 0.70 |
| Method | 0.60 | −0.90 | −0.20 |
| Dataset | 0.55 | 0.10 | 0.05 |
| Contribution | 0.70 | 0.90 | −0.40 |

**Task** có tương quan dương ở cả ba encoder. **Method** lại đổi chiều. Qwen4B có F1 Method thấp nhất (0,6744), nhưng đạt nDCG Method cao nhất với SPECTER2 (0,4438). Cùng đầu ra này chỉ đạt 0,4847 với SBERT, thấp nhất trong năm LLM trên encoder đó. Một cách diễn đạt có thể khớp ít ý chuẩn hơn mà vẫn giữ được thuật ngữ giúp phân biệt các ứng viên. Cần kiểm tra nội dung cụ thể để xác nhận giả thuyết này.

**Dataset** minh họa sự khác nhau giữa thứ tự và độ lớn. SBERT có ρ = 0,55 nhưng năm model chỉ cách nhau tối đa 0,0016 nDCG. Với 5 LLM, ngay cả |ρ| = 0,90 trong bảng cũng có p hai phía khoảng 0,083. Cả 15 hệ số là kết quả khám phá, chưa hiệu chỉnh đa so sánh.

### 4.3. Khi trích xuất thiếu hoặc dư, ứng viên liên quan có tụt hạng?

Cả 60 bài TEST Exp A đều nằm trong kho ứng viên, nhưng không bài nào là bài mốc TEST Exp B. Vì vậy, ta chỉ có thể kiểm tra trực tiếp lỗi ở phía ứng viên. Đối chiếu danh sách ý đã khớp và ý dư của Exp A với văn bản thực tế trong Exp B, bỏ qua thứ tự ý, cho 1.471/1.500 trường khớp. Loại 29 trường chưa xác nhận được khỏi phân tích này. Các bảng theo model vẫn dùng điểm TEST chính thức của mỗi thí nghiệm.

Với cùng một bài mốc, một ứng viên liên quan (nhãn 2 hoặc 3) và cùng khía cạnh, so hạng trung bình của các LLM có lỗi với nhóm khớp đủ ít nhất một ý chuẩn, không dư và không thiếu. Chỉ giữ trường hợp có cả hai nhóm. Ví dụ, nếu nhóm có lỗi xếp ứng viên thứ 30 còn nhóm khớp đủ xếp thứ 20 thì tính một lần tụt hạng.

| Loại lỗi ở ứng viên | Số trường hợp so được | SBERT tụt / hòa / tăng | SPECTER2 tụt / hòa / tăng | TF-IDF tụt / hòa / tăng |
|---|---:|---:|---:|---:|
| Chỉ thiếu ý | 14 | 6 / 3 / 5 | 6 / 2 / 6 | 3 / 0 / 11 |
| Chỉ dư ý | 21 | 11 / 0 / 10 | 10 / 0 / 11 | 12 / 0 / 9 |
| Vừa thiếu vừa dư | 15 | 6 / 3 / 6 | 4 / 2 / 9 | 7 / 0 / 8 |

Với SBERT, ứng viên có ý dư tụt hạng 11 lần và tăng hạng 10 lần. Chưa thấy một loại lỗi nào liên tục làm giảm hạng ở cả ba encoder. Các nhóm nhỏ, có thể lặp ứng viên và cùng một truy vấn có thể góp mặt ở nhiều nhóm. Vì cả bài mốc và các ứng viên khác cũng đổi biểu diễn khi thay LLM, ta không thể quy biến động hạng cho riêng lỗi đang xét. Một thay đổi ngoài top 10 cũng có thể không làm đổi nDCG@10.

## 5. Phân tích độ nhạy · Vai trò của trọng số Full

**Giả thuyết cần kiểm tra.** Nếu điểm của các LLM gần nhau một phần vì hệ thống dựa nhiều vào văn bản chung, giảm trọng số Full sẽ làm chênh lệch giữa chúng rõ hơn. Nếu khoảng cách vẫn nhỏ ở mọi mức, lời giải thích này sẽ yếu đi. Ta theo dõi cả khoảng cách giữa các LLM và điểm trung bình vì một cấu hình cho kết quả giống nhau vẫn có thể xếp hạng kém.

Với mỗi encoder và LLM, thay α của BO4 hoặc β của BF4 theo năm mức, giữ nguyên tỷ lệ giữa các facet BO4. Ví dụ, giảm α của SBERT từ 90% xuống 50% khiến phần Dataset tăng từ 4% lên 20% nếu có đủ dữ liệu. Tổng cộng có 3 encoder × 5 LLM × 2 phương pháp × 5 mức = 150 cấu hình. Khi chạy lại trọng số gốc, toàn bộ 3.015 điểm nDCG@10 theo truy vấn khớp Stage 2.

**Mốc 0%** vẫn dùng Full cho cặp thiếu facet. **Mốc 100%** loại bỏ điểm facet trực tiếp. TF-IDF vẫn có thể cho điểm khác nhau vì từ vựng và IDF được học trên văn bản của từng nguồn.

### 5.1. Khoảng cách giữa năm LLM

| Encoder | Phương pháp | 0% | 25% | 50% | 75% | 100% | Gốc |
|---|---:|---:|---:|---:|---:|---:|---:|
| SBERT | BO4 | 0.0484 | 0.0339 | 0.0123 | 0.0105 | 0.0000 | 0.0023 |
| SBERT | BF4 | 0.0294 | 0.0275 | 0.0149 | 0.0042 | 0.0000 | 0.0064 |
| SPECTER2 | BO4 | 0.0174 | 0.0173 | 0.0251 | 0.0138 | 0.0000 | 0.0058 |
| SPECTER2 | BF4 | 0.0335 | 0.0237 | 0.0113 | 0.0049 | 0.0000 | 0.0053 |
| TF-IDF | BO4 | 0.0638 | 0.0468 | 0.0344 | 0.0206 | 0.0077 | 0.0200 |
| TF-IDF | BF4 | 0.0095 | 0.0114 | 0.0177 | 0.0078 | 0.0056 | 0.0054 |

Từ 0% đến 75%, khoảng cách giảm ở cả sáu cấu hình. Chọn 75% để vẫn giữ tín hiệu facet. Với SPECTER2 BO4 và TF-IDF BF4, khoảng cách đạt đỉnh ở 50%, nên xu hướng giảm không đơn điệu.

Chênh lệch dưới đây bằng khoảng cách ở 0% trừ khoảng cách ở 75%. Khoảng 95% dùng bootstrap ghép cặp 10.000 lần theo 35 bài mốc, tính lại cực đại và cực tiểu mỗi lần.

| Encoder | Phương pháp | Mức giảm | Khoảng 95% |
|---|---:|---:|---:|
| sentence-bert | BO4 | 0.0379 | [0.0142, 0.0738] |
| sentence-bert | BF4 | 0.0252 | [0.0064, 0.0519] |
| tfidf | BO4 | 0.0433 | [0.0015, 0.0903] |
| tfidf | BF4 | 0.0017 | [-0.0067, 0.0254] |
| specter2 | BO4 | 0.0036 | [-0.0045, 0.0592] |
| specter2 | BF4 | 0.0286 | [0.0073, 0.0603] |

Bốn trong sáu khoảng nằm hoàn toàn trên 0. Kết quả rõ nhất ở SBERT cho cả hai phương pháp. Cần phân biệt điểm trung bình và trải nghiệm từng truy vấn. Ở SBERT BF4 mức 75%, khoảng cách giữa các điểm macro chỉ là 0,0042, nhưng nếu tính khoảng cách trên từng truy vấn rồi lấy trung bình theo facet, con số là 0,0765. Những khác biệt theo từng bài mốc có thể bù trừ khi tổng hợp.

### 5.2. Chất lượng trung bình của năm LLM

| Encoder | Phương pháp | 0% | 25% | 50% | 75% | 100% | Gốc |
|---|---:|---:|---:|---:|---:|---:|---:|
| SBERT | BO4 | 0.6412 | 0.6674 | 0.6899 | 0.7042 | 0.6975 | 0.7008 |
| SBERT | BF4 | 0.3864 | 0.4601 | 0.5164 | 0.5321 | 0.5283 | 0.5349 |
| SPECTER2 | BO4 | 0.5626 | 0.6017 | 0.6338 | 0.6429 | 0.6463 | 0.6450 |
| SPECTER2 | BF4 | 0.3389 | 0.4296 | 0.4929 | 0.5169 | 0.5132 | 0.5177 |
| TF-IDF | BO4 | 0.3251 | 0.3466 | 0.3730 | 0.3711 | 0.3641 | 0.3738 |
| TF-IDF | BF4 | 0.2317 | 0.2469 | 0.2780 | 0.3201 | 0.2956 | 0.3145 |

**Ổn định hơn có đồng nghĩa với tốt hơn?** Với SBERT BO4, tăng Full từ 75% lên 100% làm khoảng cách giữa các LLM về 0, nhưng điểm trung bình giảm từ 0,7042 xuống 0,6975. Ở 100%, SBERT chỉ dùng văn bản chung nên không còn cách nào để LLM ảnh hưởng đến thứ hạng. Vì thế, mức 0 ở cột này là hệ quả của công thức.

Trong 5/6 cấu hình, ít nhất một mức kết hợp vượt 100% Full về điểm trung bình. Ngoại lệ là SPECTER2 BO4. Đây là so sánh mô tả trên TEST. Nó gợi ý facet có thể bổ sung thông tin hữu ích, nhưng chưa đủ để chọn một tỷ lệ tối ưu chung.

### 5.3. Khi tăng vai trò của facet, F1 có dự báo thứ hạng tốt hơn?

| Spearman giữa micro-F1 và nDCG | 0% Full | 25% | 50% | 75% | Gốc |
|---|---:|---:|---:|---:|---:|
| SBERT BO4 | 0.20 | 0.10 | 0.10 | 0.70 | 0.20 |
| SBERT BF4 | 0.30 | 0.30 | 0.40 | 0.90 | 0.60 |
| SPECTER2 BO4 | 0.20 | 0.80 | −0.60 | 0.10 | 0.10 |
| SPECTER2 BF4 | 0.10 | 0.10 | −0.50 | 0.70 | 0.50 |
| TF-IDF BO4 | 0.20 | 0.10 | 0.20 | 0.00 | 0.30 |
| TF-IDF BF4 | 0.30 | 0.60 | 0.10 | 0.40 | 0.30 |

**Khoảng cách lớn hơn không đồng nghĩa với F1 dự báo tốt hơn.** Khi giảm Full từ 75% xuống 0% ở SBERT BF4, chênh lệch nDCG giữa năm model tăng từ 0,0042 lên 0,0294, nhưng ρ giảm từ 0,90 xuống 0,30. Lựa chọn LLM có ảnh hưởng rõ hơn đến điểm, song thứ tự các LLM lại ít giống thứ tự F1 hơn. Không thấy xu hướng tăng đều của ρ khi tăng trọng số facet. Mốc 100% Full được bỏ khỏi bảng vì hai encoder dense cho điểm đồng nhất nên ρ không xác định, còn TF-IDF vẫn phụ thuộc IDF từng nguồn.

## 6. Discussion · Từ độ chính xác đến hiệu quả gợi ý

**Kết luận cho câu hỏi trung tâm.** F1 trả lời liệu LLM có giữ đúng các ý được gán nhãn. Xếp hạng còn phụ thuộc việc các ý đó có giúp phân biệt bài liên quan với hàng nghìn ứng viên khác hay không. Trong thiết lập này, F1 cung cấp một tín hiệu tham khảo rõ hơn cho BF4 với hai encoder dense, nhưng chưa đủ để chọn LLM thay cho đánh giá trực tiếp trên bài toán gợi ý. Kết quả về trọng số dưới đây giải thích vì sao có thể dùng chung một cấu hình để so sánh nhiều LLM mà vẫn cần đo hiệu quả từng model.

### 6.1. Khả năng chuyển giao trọng số

**Có cần chọn lại trọng số mỗi khi đổi LLM?** Ta kiểm tra trước một câu hỏi hẹp hơn. Nếu giữ trọng số đã chọn bằng Silver, điểm thấp hơn bao nhiêu so với mức cao nhất quan sát được khi thử thêm năm tỷ lệ Full?

Ví dụ, SBERT BO4 dùng 90% Full từ Stage 1 và đạt trung bình 0,7008 trên năm LLM. Trong các mức đã thử, 75% Full cho 0,7042. Khoảng cách là 0,0034. Cột cuối thực hiện phép so sánh tương tự riêng cho từng LLM, rồi lấy khoảng cách lớn nhất để kiểm tra xem trung bình có che khuất trường hợp nào giảm mạnh hay không.

| Encoder | Phương pháp | Gốc | Cao nhất | Chênh lệch | Lớn nhất theo LLM |
|---|---:|---:|---:|---:|---:|
| SBERT | BO4 | 0.7008 | 0.7042 | 0.0034 | 0.0098 |
| SBERT | BF4 | 0.5349 | 0.5349 | 0.0000 | 0.0011 |
| SPECTER2 | BO4 | 0.6450 | 0.6463 | 0.0013 | 0.0040 |
| SPECTER2 | BF4 | 0.5177 | 0.5177 | 0.0000 | 0.0004 |
| TF-IDF | BO4 | 0.3738 | 0.3738 | 0.0000 | 0.0088 |
| TF-IDF | BF4 | 0.3145 | 0.3201 | 0.0056 | 0.0075 |

**Trọng số chọn trên Silver chuyển giao khá tốt trong phạm vi khảo sát.** Cấu hình gốc đứng đầu 3/6 so sánh trung bình. Ở ba trường hợp còn lại, chênh lệch chỉ từ 0,0013 đến 0,0056. Khi xét riêng 30 tổ hợp, cấu hình gốc đạt mức cao nhất ở 11/30 tổ hợp. Chênh lệch lớn nhất là 0,0098 với SBERT BO4 dùng Gemma9B. Điều này ủng hộ việc dùng chung một cấu hình đã khóa khi so sánh các extractor.

**Tại sao có thể chuyển giao?** Với SBERT BO4, Full chiếm 90% điểm ngay từ đầu. Khi thiếu facet, phần trọng số tương ứng quay về Full. Năm LLM vì thế cùng dựa vào một thành phần lớn và ổn định. Phân tích độ nhạy cho thấy khi giảm vai trò của thành phần chung này, lựa chọn extractor có thể ảnh hưởng rõ hơn đến chất lượng xếp hạng. Kết quả gần nhau ở cấu hình gốc chưa chứng minh các LLM trích xuất chính xác ngang nhau.

**Phạm vi kết luận.** Độ nhạy và khả năng chuyển giao có thể cùng tồn tại. SBERT BF4 dao động khá mạnh giữa các LLM khi Full bằng 0% (0,0294), nhưng cấu hình 80% đã chọn trên Silver lại đứng đầu về điểm trung bình (0,5349). Do đó, việc chọn LLM có thể quan trọng ở những tỷ lệ khác, trong khi dùng lại tỷ lệ gốc vẫn là lựa chọn hợp lý cho phép so sánh có kiểm soát này.

**Giới hạn.** Phép thử chỉ thay α và β. Tỷ lệ giữa năm facet BO4 vẫn cố định, nên chưa đánh giá được lợi ích của việc tối ưu lại từng trọng số facet cho từng LLM. Mức cao nhất trên TEST là đối chiếu mô tả, không phải cấu hình thay thế. Các khoảng bootstrap chưa hiệu chỉnh đa so sánh. Dữ liệu Qwen8B ghép hai lượt chạy gồm 1.236 và 2.974 bài. Để kiểm tra khả năng chuyển giao chặt chẽ hơn, có thể tối ưu riêng từng LLM trên DEV và so với cấu hình Silver trên một tập đánh giá độc lập.

## 7. Phụ lục · Điểm BF4 theo từng nguồn và khía cạnh

### SBERT

| Nguồn | Problem | Task | Method | Dataset | Contribution | Macro |
|---|---:|---:|---:|---:|---:|---:|
| silver | 0.6048 | 0.6431 | 0.4874 | 0.3769 | 0.6381 | 0.5501 |
| Gemma9B | 0.5832 | 0.6469 | 0.4852 | 0.3488 | 0.6241 | 0.5376 |
| Llama8B | 0.5723 | 0.6313 | 0.4918 | 0.3473 | 0.6135 | 0.5312 |
| Qwen14B | 0.5811 | 0.6315 | 0.4957 | 0.3488 | 0.6121 | 0.5338 |
| Qwen4B | 0.5833 | 0.6410 | 0.4847 | 0.3472 | 0.6213 | 0.5355 |
| Qwen8B | 0.5937 | 0.6379 | 0.4873 | 0.3483 | 0.6149 | 0.5364 |

### SPECTER2

| Nguồn | Problem | Task | Method | Dataset | Contribution | Macro |
|---|---:|---:|---:|---:|---:|---:|
| silver | 0.5896 | 0.6014 | 0.4229 | 0.3920 | 0.5904 | 0.5192 |
| Gemma9B | 0.5774 | 0.6006 | 0.4391 | 0.3755 | 0.6029 | 0.5191 |
| Llama8B | 0.5969 | 0.5819 | 0.4390 | 0.3680 | 0.5954 | 0.5163 |
| Qwen14B | 0.5911 | 0.5921 | 0.4397 | 0.3795 | 0.5933 | 0.5191 |
| Qwen4B | 0.5951 | 0.5725 | 0.4438 | 0.3803 | 0.5808 | 0.5145 |
| Qwen8B | 0.5942 | 0.5932 | 0.4380 | 0.3744 | 0.5991 | 0.5198 |

### TF-IDF

| Nguồn | Problem | Task | Method | Dataset | Contribution | Macro |
|---|---:|---:|---:|---:|---:|---:|
| silver | 0.3966 | 0.3623 | 0.3581 | 0.3700 | 0.3182 | 0.3611 |
| Gemma9B | 0.3105 | 0.4019 | 0.3236 | 0.2473 | 0.3026 | 0.3172 |
| Llama8B | 0.2910 | 0.3651 | 0.3501 | 0.2469 | 0.3059 | 0.3118 |
| Qwen14B | 0.3057 | 0.3746 | 0.3235 | 0.2468 | 0.3200 | 0.3141 |
| Qwen4B | 0.2912 | 0.3637 | 0.3523 | 0.2483 | 0.3186 | 0.3148 |
| Qwen8B | 0.2835 | 0.3682 | 0.3488 | 0.2393 | 0.3331 | 0.3146 |

## Nguồn số liệu trong repo

[Stage 1](exp_b_reviewed_20261214/ExpB_20261214.csv) · [Stage 2](stage2/summary.csv) · [Phân tích fallback](stage2/facet_audit.csv) · [Độ nhạy](stage2/sensitivity/summary.csv) · [Bootstrap](stage2/sensitivity/comparison.csv)

[Exp A · QLoRA-V-recall trên 60 bài TEST](../../../exp_a/final/results/llm_experiment_metrics.csv) · [Tương quan và kiểm định hoán vị](stage2/extraction_link.csv) · [Đối chiếu lỗi](stage2/extraction_errors.csv) · [Mã phân tích](../stage%202/link_exp_a.py)
