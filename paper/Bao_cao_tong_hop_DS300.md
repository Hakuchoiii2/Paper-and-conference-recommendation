# DS300 · Trích xuất khía cạnh chính xác hơn có giúp gợi ý bài báo và hội nghị tốt hơn?

## Tóm tắt

Một mô hình có thể trích đúng nhiều ý trong tóm tắt nhưng vẫn bỏ sót chi tiết giúp phân biệt hai bài báo gần chủ đề. Nghiên cứu này kiểm tra mức độ tương ứng giữa hai năng lực đó trên năm mô hình ngôn ngữ lớn (LLM). Nhóm đánh giá khả năng trích xuất trên 60 bài kiểm thử, sau đó so sánh kết quả gợi ý trên 35 bài mốc và 168 bản thảo có thông tin hội nghị.

Khi người đọc chỉ định khía cạnh cần tìm, kết hợp điểm khía cạnh với tiêu đề và tóm tắt cải thiện nDCG@10 so với chỉ dùng tiêu đề và tóm tắt ở cả ba phương pháp biểu diễn. Khi đổi LLM và giữ cấu hình xếp hạng cố định, khoảng cách giữa điểm cao nhất và thấp nhất ở tác vụ này chỉ từ 0,0053 đến 0,0064. Với hội nghị, chênh lệch Hit@3 tương ứng ba bản thảo trên 168. Trong phạm vi năm LLM, **chưa đủ bằng chứng để dùng F1 trích xuất làm tiêu chí duy nhất chọn mô hình gợi ý**.

## Câu hỏi và cách tiếp cận

RQ1 xác định mô hình nào trích xuất chính xác và đầy đủ hơn. RQ2 kiểm tra điều kiện để các khía cạnh này hữu ích khi xếp hạng bài báo. Sau khi chọn cách tính điểm trên tập phát triển, RQ3 đo thay đổi khi thay LLM ở cả hai tác vụ. RQ4 đối chiếu thứ tự mô hình, lỗi trích xuất và thời gian chạy để xem các kết quả đó giải thích được gì về chất lượng gợi ý.

## Thiết kế nghiên cứu

Đầu vào là tiêu đề và tóm tắt. LLM trích xuất năm khía cạnh gồm vấn đề nghiên cứu (Problem), nhiệm vụ (Task), phương pháp (Method), dữ liệu (Dataset) và đóng góp (Contribution). Nhóm dùng ba cách biểu diễn văn bản để tính độ tương đồng cosine. TF-IDF dựa trên từ vựng, còn Sentence-BERT (SBERT) và SPECTER2 mã hóa văn bản thành vector ngữ nghĩa. So sánh các LLM trong cùng một cột kết quả giúp giữ cố định encoder và quy tắc xếp hạng.

| Nhánh | Dữ liệu | Cách đánh giá |
|---|---|---|
| Exp A | Gold400 chia 280 huấn luyện, 60 validation, 60 test | So các ý trích xuất với nhãn chuẩn bằng Precision, Recall và F1 |
| Exp B | 4.210 bài, 50 bài mốc, trong đó 35 mốc TEST | Mỗi mốc xếp 4.209 ứng viên. nDCG@10 ưu tiên bài liên quan cao ở đầu danh sách |
| Conference | 602 bài lịch sử đến hết 2015, 168 bài TEST giai đoạn 2016–2019, 30 hội nghị | Hit@3 đo tỷ lệ hội nghị đã đăng bài nằm trong ba gợi ý đầu. MRR là trung bình nghịch đảo thứ hạng của hội nghị đó |

Validated Silver là bộ mô tả khía cạnh đã qua kiểm duyệt và bổ sung. Stage 1 dùng nguồn này để chọn cấu hình. Stage 2 thay bằng đầu ra của từng LLM ở cả hai phía, giữ cấu hình đã khóa trong từng tác vụ. Nhãn liên quan của Exp B và hội nghị đã đăng bài vẫn giữ nguyên. Hội nghị đã đăng là một lựa chọn quan sát được, chưa bao quát mọi hội nghị phù hợp.

## Dữ liệu được tạo và nối giữa các thí nghiệm như thế nào?

Ba nguồn dữ liệu đóng vai trò khác nhau. **Gold400** dùng để đánh giá các ý trích xuất. **Validated Silver** là mô tả nội dung bài báo đã qua kiểm tra, dùng làm đầu vào tham chiếu cho xếp hạng. **Nhãn xếp hạng** cho biết một ứng viên liên quan đến bài mốc đến đâu hoặc bài đã được đăng ở hội nghị nào. Một bài có facet chính xác vẫn có thể ít liên quan đến một truy vấn cụ thể.

| Nhánh | Dữ liệu đầu vào | Đầu ra chuyển sang bước tiếp theo |
|---|---|---|
| Corpus chung | CSFCube và SciFact | 4.210 bài có mã `paper_id`, tiêu đề và tóm tắt |
| Exp A | 400 bài được chọn để kiểm duyệt | Nhãn trích xuất, năm bộ tham số QLoRA và điểm TEST |
| Kiểm tra Silver | Facet ban đầu, câu nguồn và Gold400 | Một bản Validated Silver dùng chung cho Stage 1 |
| Exp B | 50 bài mốc ghép với kho 4.210 bài | Nhãn liên quan cho từng cặp và danh sách truy vấn đủ điều kiện |
| Conference | Metadata hội nghị và năm của CSFCube | Kho lịch sử, danh mục 30 hội nghị và 168 bài kiểm thử |
| Stage 2 của hai tác vụ | Năm mô hình từ Exp A trích xuất trên cùng corpus | Năm nguồn facet thay thế cho cùng ID, giữ nguyên nhãn xếp hạng |

### A. Từ dữ liệu gốc đến Gold400 và năm LLM

**Chuẩn hóa corpus.** Từ 4.207 bản ghi CSFCube, nhóm gộp các bản ghi trùng, giảm 25 bản ghi dư và giữ 4.182 bài. Thêm 28 bài SciFact tạo kho 4.210 bài cho Exp B. Nhánh hội nghị chỉ dùng phần CSFCube. Các bước sau nối bằng mã bài thay vì vị trí dòng.

**Chọn và kiểm duyệt Gold.** Nhật ký Silver ban đầu ghi Qwen3-4B-Instruct-2507 cho cả 4.210 bài. Từ 3.109 bài đủ điều kiện, quy tắc chọn Gold ưu tiên số facet có nội dung, tiếp theo là số concept có căn cứ, cuối cùng dùng mã bài để phân xử đồng hạng. Những ví dụ đã dùng để phát triển prompt và bài có lỗi chất lượng thuộc diện loại ở bước chọn. Nhóm rà soát và xác nhận bộ 400 bài với sự hỗ trợ của AI. Vì ưu tiên đầu ra ban đầu đầy đủ, mẫu Gold có thể ít đại diện cho các bài thiếu thông tin.

**Chia tập và huấn luyện.** Nhóm tinh chỉnh Gemma 2 9B, Llama 3.1 8B và ba phiên bản Qwen3 (4B, 8B, 14B) bằng QLoRA. Cả năm mô hình dùng chung 280 bài Train, 60 Validation và 60 Test. Mỗi ví dụ huấn luyện chứa các ý cùng mã câu làm bằng chứng. Đối chiếu theo ID cho thấy cả 280 bài giữ đúng các concept Gold khi bỏ qua thứ tự, và nhãn 60 Validation cùng 60 Test cũng khớp Gold. Nhóm chọn checkpoint theo Micro-F1 trên Validation, ưu tiên Recall rồi epoch sớm hơn nếu hòa. Quy trình V-recall gồm trích năm khía cạnh, rà lại theo văn bản nguồn và bổ sung Task/Method. Đánh giá TEST dùng cùng quy tắc ghép ý, với ngưỡng tương đồng embedding 0,85.

### B. Từ Silver ban đầu đến Validated Silver

Nhóm dùng Qwen3-4B-Instruct-2507 để trích xuất năm khía cạnh cho 4.210 bài, sau đó kiểm tra từng khía cạnh dựa trên tiêu đề và tóm tắt. Bộ Gold400 được chia thành 280 bài để hiệu chỉnh quy tắc và 120 bài để đánh giá quy trình kiểm tra.

Hệ thống tách văn bản thành câu và dùng mô hình embedding để tìm các câu có nội dung gần với từng khía cạnh. Qwen3-4B đối chiếu thông tin trích xuất với các câu nguồn, đánh giá mức độ hỗ trợ và đề xuất chỉnh sửa. Nhóm rà soát các trường hợp cần xác minh và lấy mẫu 5% trong nhóm được tự động chấp nhận để kiểm tra chất lượng. Sau khi hợp nhất các quyết định, nhóm dùng cùng bộ Validated Silver cho Stage 1 của cả hai tác vụ.

### C. Exp B · Từ 50 bài mốc đến nhãn xếp hạng

**Chọn bài mốc.** Nhóm chọn 50 bài từ Validated Silver nhằm bao phủ nhiều chủ đề nghiên cứu. Độ tương đồng giữa hai bài được tính bằng all-MiniLM-L6-v2 với trọng số 40% cho Problem, 30% cho Task và 30% cho Method. Với mỗi ứng viên, nhóm xác định mốc gần nhất trong tập đã chọn. Nhóm so sánh các điểm tương đồng này, chọn ứng viên có điểm thấp nhất và chỉ nhận điểm dưới 0,75. Trong 50 bài mốc, 15 bài dùng để chọn trọng số và 35 bài dùng để đánh giá.

**Tạo và chấm cặp.** Loại chính bài mốc, ghép với 4.209 ứng viên còn lại để tạo 210.450 cặp có hướng. Theo hồ sơ Stage 1, hai lượt GPT-5.6 Luna chấm độc lập sáu tiêu chí. Mỗi cặp nhận một nhãn liên quan tổng thể và năm nhãn riêng cho từng khía cạnh. Giữ nhãn đồng thuận, chuyển bất đồng cho GPT-6.0 Luna phân xử qua API. Nhãn 0, 1, 2, 3 lần lượt biểu thị không liên quan, liên quan yếu, liên quan và rất liên quan. Nhãn null nghĩa là không đủ căn cứ, bị bỏ qua khi chấm tiêu chí đó. Nhãn 0 vẫn được giữ.

| Tập | Bài mốc | Overall | Problem | Task | Method | Dataset | Contribution | Tổng truy vấn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| DEV | 15 | 14 | 15 | 14 | 15 | 13 | 15 | 86 |
| TEST | 35 | 35 | 35 | 35 | 34 | 28 | 34 | 201 |

Một truy vấn được đưa vào đánh giá khi bài mốc có đủ thông tin cho tiêu chí đang xét và có ít nhất một ứng viên nhận điểm dương. Nhóm dùng 86 truy vấn DEV để chọn cấu hình và giữ cố định 201 truy vấn TEST khi so sánh năm LLM.

### D. Conference · Từ metadata đến tập kiểm thử theo thời gian

1. **Chuẩn hóa hội nghị.** Bắt đầu từ 4.182 bài CSFCube đã gộp trùng. Đối chiếu tên venue, biến thể tên và thông tin nguồn với danh mục ICORE, ACL Anthology và Crossref. Bản mapping 4 có 1.144 bài khớp. Bản 5 rà lại danh tính hội nghị và track, sửa 26 ID hội nghị đồng tổ chức, chuyển 36 bài ra ngoài phạm vi và 18 bài sang chưa rõ. Còn 1.090 bài khớp, trong đó 1.089 bài xác định được năm. Con số 26 là số ID được sửa, không trừ thêm khỏi tổng.
2. **Dựng kho lịch sử.** Lấy bài đến hết năm 2015 để tạo hồ sơ hội nghị và dùng bài 2016–2019 làm truy vấn. Trong 163 hội nghị đã ánh xạ, 40 hội nghị đạt ngưỡng ít nhất 5 bài trước khi lọc năm. Yêu cầu thêm ít nhất 3 bài lịch sử và 1 bài kiểm thử để giữ 30 hội nghị. Loại trùng mã bài, tiêu đề hoặc tóm tắt chuẩn hóa giữa hai tập. Sau bước dựng danh mục và chia thời gian có 602 bài lịch sử, 186 bài kiểm thử và 30 hội nghị ứng viên.
3. **Hoàn thiện tập đánh giá.** Sau khi lọc trùng, tập kiểm thử gồm 168 bài thuộc 28 hội nghị. Mỗi bài được xếp hạng trên toàn bộ danh mục 30 hội nghị. Nhóm chọn cấu hình bằng đánh giá chéo trên 602 bài lịch sử.

### E. Cách cố định điều kiện so sánh

Mỗi LLM trích xuất năm khía cạnh cho cùng 4.210 bài. Với Exp B, nhóm dùng đầu ra của cùng một LLM cho bài mốc và các ứng viên. Với Conference, nhóm dùng đầu ra của cùng một LLM cho cả 602 bài lịch sử và 168 bài kiểm thử. Tiêu đề, tóm tắt, danh sách ứng viên và nhãn đánh giá được giữ cố định. Riêng TF-IDF học lại từ vựng và IDF theo từng nguồn.

**Cấu hình dùng khi đổi LLM.** Với bài báo, nhóm chọn trọng số trên DEV theo nDCG@10 tổng thể hoặc trung bình năm khía cạnh. Với hội nghị, nhóm chọn cấu hình qua đánh giá chéo năm phần trên kho lịch sử. Trong cả hai tác vụ, Full là độ tương đồng giữa hai văn bản gồm tiêu đề và tóm tắt. Nếu một trong hai bài thiếu khía cạnh đang so sánh, hệ thống dùng điểm Full cho thành phần đó.

| Tác vụ | Biểu diễn | Trọng số Full | Tỷ lệ bên trong phần khía cạnh |
|---|---|---:|---|
| Bài báo tổng thể | SBERT | 90% | 20 / 20 / 20 / 40 / 0 |
| Bài báo tổng thể | SPECTER2 | 80% | 0 / 40 / 0 / 30 / 30 |
| Bài báo tổng thể | TF-IDF | 70% | 70 / 30 / 0 / 0 / 0 |
| Bài báo theo khía cạnh | SBERT, SPECTER2 | 80% | Toàn bộ phần còn lại dành cho khía cạnh được hỏi |
| Bài báo theo khía cạnh | TF-IDF | 70% | Toàn bộ phần còn lại dành cho khía cạnh được hỏi |
| Hội nghị | SPECTER2 | 30% | 10 / 40 / 0 / 50 / 0 |

Các tỷ lệ trong cột cuối tính theo phần trăm, theo thứ tự Problem, Task, Method, Dataset, Contribution. Ví dụ, Dataset chiếm 40% của phần 10% còn lại ở SBERT tổng thể, tức 4% tổng điểm khi cả hai bài có Dataset. Trọng số cố định giữa các LLM trong từng dòng. Mỗi tác vụ có thể dùng một bộ trọng số riêng.

## RQ1 · Các LLM trích xuất năm khía cạnh khoa học từ tiêu đề và tóm tắt với độ chính xác và độ bao phủ như thế nào?

Năm mô hình dùng cùng tập TEST và quy trình QLoRA-V-recall. Precision đo tỷ lệ ý trích ra khớp tham chiếu. Recall đo tỷ lệ ý chuẩn tìm lại được. Micro-F1 gộp số ý đúng, dư và thiếu, còn Macro-F1 cho mỗi khía cạnh trọng số bằng nhau. Dẫn chứng trong văn bản hỗ trợ kiểm tra nguồn khi trích xuất. Phạm vi đánh giá ở đây là độ khớp của các ý, chưa chấm riêng chất lượng dẫn chứng.

| LLM | Precision | Recall | Micro-F1 | Macro-F1 | Bài dùng dự phòng / 60 |
|---|---:|---:|---:|---:|---:|
| Gemma9B | 0,6745 | 0,6892 | 0,6818 | 0,7039 | 0 |
| Qwen8B | 0,6317 | 0,7072 | 0,6673 | 0,6767 | 3 |
| Llama8B | 0,6351 | 0,6554 | 0,6451 | 0,6528 | 1 |
| Qwen14B | 0,6121 | 0,6633 | 0,6367 | 0,6562 | 0 |
| Qwen4B | 0,5932 | 0,6275 | 0,6099 | 0,6293 | 2 |

| F1 theo LLM | Problem | Task | Method | Dataset | Contribution |
|---|---:|---:|---:|---:|---:|
| Gemma9B | 0,6424 | 0,7543 | 0,7175 | 0,8451 | 0,5600 |
| Qwen8B | 0,6154 | 0,6800 | 0,7401 | 0,7895 | 0,5585 |
| Llama8B | 0,4800 | 0,6556 | 0,7357 | 0,8451 | 0,5476 |
| Qwen14B | 0,5629 | 0,6377 | 0,7314 | 0,8571 | 0,4921 |
| Qwen4B | 0,5422 | 0,6200 | 0,6744 | 0,8000 | 0,5098 |

**Gemma9B có Precision cao nhất và dẫn đầu cả hai cách tổng hợp F1.** Trên năm mô hình, Precision nằm trong khoảng 59,32–67,45% và Recall trong khoảng 62,75–70,72%. Qwen8B có Recall cao nhất và F1 Method cao nhất. Qwen14B đứng đầu Dataset. Với cả năm LLM, F1 Dataset cao hơn Contribution. F1 Dataset đo độ khớp trên 60 bài tham chiếu, không cho biết bao nhiêu bài trong kho 4.210 bài thực sự có tên bộ dữ liệu. Hai đại lượng này cần được tách biệt khi đọc RQ3.

Gold400 có AI hỗ trợ, đã được con người kiểm tra và từng được xem trong quá trình phát triển. Kết quả phản ánh bộ tham chiếu nội bộ, chưa xác nhận khả năng tổng quát hóa trên một tập độc lập bên ngoài.

## RQ2 · Khi nào dùng khía cạnh giúp xếp hạng tốt hơn chỉ dùng tiêu đề và tóm tắt?

Giữ cố định Validated Silver. BO1 chỉ so tiêu đề và tóm tắt (Full). BO2 trung bình đều năm điểm khía cạnh. BO3 dùng trọng số chọn trên DEV. BO4 kết hợp Full với điểm khía cạnh có trọng số. Với truy vấn theo một khía cạnh, BF1 dùng Full, BF3 chỉ dùng khía cạnh mục tiêu, BF4 kết hợp cả hai. Điểm BF là trung bình đều của năm nDCG@10 theo khía cạnh, tính trên 166 truy vấn đủ điều kiện.

| Encoder | BO1 | BO2 | BO3 | BO4 | BF1 | BF3 | BF4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sentence-BERT | 0,6975 | 0,5599 | 0,6212 | 0,6925 | 0,5283 | 0,3900 | 0,5501 |
| SPECTER2 | 0,6463 | 0,5594 | 0,5575 | 0,6475 | 0,5132 | 0,3234 | 0,5192 |
| TF-IDF | 0,3687 | 0,2227 | 0,3119 | 0,4058 | 0,3019 | 0,2411 | 0,3611 |

**Tìm bài tổng thể.** Ba phép so sánh tách riêng đóng góp của từng quyết định.

1. **Chia văn bản thành khía cạnh (BO2 so với BO1).** Trung bình đều năm điểm khía cạnh cho điểm thấp hơn ở cả ba encoder. Với SBERT, nDCG@10 giảm từ 0,6975 xuống 0,5599.
2. **Điều chỉnh tỷ trọng giữa các khía cạnh (BO3 so với BO2).** Điểm tăng ở SBERT và TF-IDF nhưng giảm nhẹ ở SPECTER2. Cả ba kết quả BO3 vẫn thấp hơn BO1.
3. **Kết hợp hai nguồn thông tin (BO4 so với BO1).** Mức thay đổi là +0,0371 với TF-IDF, +0,0012 với SPECTER2 và −0,0050 với SBERT. Không có lợi thế nhất quán cho tìm kiếm tổng thể. BO3 và BO4 được tối ưu riêng nên không thể quy toàn bộ chênh lệch giữa chúng cho một thành phần duy nhất.

**Tìm theo yêu cầu cụ thể.** BF4 vượt BF1 ở cả ba encoder. Khoảng bootstrap 95% của mức tăng nằm trên 0 với Sentence-BERT [+0,0100, +0,0336] và TF-IDF [+0,0308, +0,0873], còn SPECTER2 có khoảng [−0,0067, +0,0196]. BF3 thấp hơn BF1 ở cả ba encoder. Như vậy, bằng chứng rõ nhất ủng hộ việc kết hợp ngữ cảnh chung với đúng khía cạnh người đọc yêu cầu. Kết quả trung bình này không bảo đảm từng khía cạnh đều tăng.

**Vì sao dùng BO4 và BF4 ở bước tiếp theo?** Cả hai đều cho phép đầu ra LLM tác động đến điểm trong khi vẫn giữ ngữ cảnh bài báo. Nếu chọn BO1 với SBERT chỉ vì điểm cao nhất, thay LLM sẽ không thay đổi đầu vào của bộ xếp hạng. Khi đó không thể đo ảnh hưởng của LLM.

## RQ3 · Khi giữ cách xếp hạng cố định, đổi LLM ảnh hưởng bao nhiêu?

### Bài báo

Mỗi ô ghi nDCG@10 **tổng thể / theo khía cạnh** (BO4 / BF4). Dòng cuối lấy điểm cao nhất trừ thấp nhất của năm LLM, loại Silver khỏi phép tính.

| Nguồn | Sentence-BERT | SPECTER2 | TF-IDF |
|---|---:|---:|---:|
| silver | 0,6925 / 0,5501 | 0,6475 / 0,5192 | 0,4058 / 0,3611 |
| Gemma9B | 0,7006 / 0,5376 | 0,6473 / 0,5191 | 0,3861 / 0,3172 |
| Qwen8B | 0,7022 / 0,5364 | 0,6427 / 0,5198 | 0,3661 / 0,3146 |
| Llama8B | 0,7001 / 0,5312 | 0,6485 / 0,5163 | 0,3703 / 0,3118 |
| Qwen14B | 0,7000 / 0,5338 | 0,6428 / 0,5191 | 0,3783 / 0,3141 |
| Qwen4B | 0,7011 / 0,5355 | 0,6439 / 0,5145 | 0,3680 / 0,3148 |
| Khoảng cách | 0,0023 / 0,0064 | 0,0058 / 0,0053 | 0,0200 / 0,0054 |

Ở bài toán tổng thể, khoảng cách giữa các LLM lớn nhất với TF-IDF (0,0200), tiếp đến SPECTER2 (0,0058) và SBERT (0,0023). Khi tìm theo khía cạnh, cả ba khoảng cách nằm trong khoảng 0,0053–0,0064. Với SBERT, khi so 10 cặp LLM trên từng bài mốc, hai danh sách tổng thể có trung bình 9,42 bài chung trong top 10, bỏ qua thứ tự. Với Contribution, con số này giảm còn 7,91. Điểm gần nhau vẫn có thể đi kèm các bài gợi ý khác nhau. Khoảng bootstrap 95% giữa hai mô hình dẫn đầu đều chứa 0 trong sáu cấu hình, nên chưa đủ căn cứ khẳng định một mô hình thắng ổn định.

### Hội nghị

Bảng dưới dùng SPECTER2, thay đồng thời nguồn trích xuất cho kho lịch sử và bài cần gợi ý. Hit@1, Hit@3 và MRR thuộc cấu hình kết hợp đã khóa. Hai cột cuối là Hit@3 khi chỉ sử dụng năm khía cạnh với cách gán trọng số khác nhau. Tỷ lệ bù cho biết mức sử dụng điểm Full khi thiếu khía cạnh.

| Nguồn | Bù Full | Hit@1 | Hit@3 | MRR | Hit@3 tối ưu | Hit@3 đều |
|---|---:|---:|---:|---:|---:|---:|
| Silver | 15,00% | 27,98% | 53,57% | 0,4618 | 55,36% | 55,36% |
| Gemma9B | 32,22% | 26,19% | 54,17% | 0,4504 | 53,57% | 54,17% |
| Qwen8B | 31,53% | 25,00% | 54,17% | 0,4449 | 58,33% | 54,17% |
| Llama8B | 30,14% | 25,00% | 54,17% | 0,4487 | 53,57% | 53,57% |
| Qwen14B | 31,32% | 26,79% | 52,38% | 0,4535 | 54,17% | 53,57% |
| Qwen4B | 33,56% | 25,60% | 53,57% | 0,4516 | 54,76% | 53,57% |

Chênh lệch Hit@3 ở cấu hình khóa là 1,79 điểm phần trăm, tương ứng 91 so với 88 bài trúng trong 168 bài. Gemma9B, Qwen8B và Llama8B cùng đạt 54,17%. Qwen14B có Hit@3 thấp nhất nhưng MRR cao nhất trong năm LLM. Hai chỉ số có thể đổi thứ tự vì đưa hội nghị đúng từ vị trí thứ ba lên thứ nhất làm MRR tăng nhưng Hit@3 giữ nguyên.

Với trọng số khía cạnh tối ưu, Qwen8B đạt 58,33% và khoảng cách giữa các LLM tăng lên 4,76 điểm phần trăm. Đây là cấu hình bổ sung. Giữ kết quả của cấu hình khóa làm so sánh chính giúp tránh chọn phương pháp theo kết quả TEST.

**Thứ tự có giữ nguyên giữa hai tác vụ?** Ngay khi cùng dùng SPECTER2, Llama8B đứng đầu BO4, Qwen8B đứng đầu BF4 và Qwen14B đứng đầu MRR hội nghị. Ba LLM đồng hạng Hit@3. Cùng một encoder vẫn cho các lựa chọn khác nhau tùy mục tiêu. Hai tác vụ còn khác tập dữ liệu, cách gộp điểm và trọng số nên chưa thể tách riêng tác động của từng yếu tố.

## RQ4 · Chất lượng trích xuất, kiểu lỗi và thời gian chạy liên hệ thế nào với kết quả gợi ý?

### 1. Thứ tự theo F1 có giống thứ tự theo chất lượng gợi ý?

Bảng ghép các kết quả đã có, theo Micro-F1 giảm dần. Cột bài báo dùng Sentence-BERT, cột hội nghị dùng SPECTER2 kết hợp đã khóa. So sánh thứ tự trong từng cột vì nDCG, Hit@3 và MRR có ý nghĩa khác nhau.

| LLM | Micro-F1 | BO4 | BF4 | Hit@3 hội nghị | MRR hội nghị | Giờ chạy Exp A |
|---|---:|---:|---:|---:|---:|---:|
| Gemma9B | 0,6818 | 0,7006 | 0,5376 | 54,17% | 0,4504 | 5,60 |
| Qwen8B | 0,6673 | 0,7022 | 0,5364 | 54,17% | 0,4449 | 4,86 |
| Llama8B | 0,6451 | 0,7001 | 0,5312 | 54,17% | 0,4487 | 3,74 |
| Qwen14B | 0,6367 | 0,7000 | 0,5338 | 52,38% | 0,4535 | 5,79 |
| Qwen4B | 0,6099 | 0,7011 | 0,5355 | 53,57% | 0,4516 | 3,29 |

Gemma9B đứng đầu F1 và BF4 nhưng Qwen8B dẫn đầu BO4. Qwen4B đứng cuối F1 lại đứng thứ hai về BO4 và MRR hội nghị. Kết quả này cho thấy cần đánh giá đầu ra theo mục tiêu sử dụng.

Spearman ρ đo độ giống nhau về thứ tự giữa Micro-F1 và điểm tác vụ. ρ gần +1 nghĩa là hai thứ tự gần trùng nhau, gần −1 là gần đảo ngược. Bảng sử dụng hạng trung bình khi đồng điểm và p hai phía từ toàn bộ 120 hoán vị của năm LLM. Với hội nghị, nhóm tính từ Bảng 3 của báo cáo Conference. Mỗi hệ số dựa trên năm mô hình, dù điểm của từng mô hình được tính từ nhiều truy vấn.

| Encoder và tác vụ | ρ với BO4 | ρ với BF4 |
|---|---:|---:|
| sentence-bert | 0,20 (p = 0,783) | 0,60 (p = 0,350) |
| specter2 | 0,10 (p = 0,950) | 0,50 (p = 0,450) |
| tfidf | 0,30 (p = 0,683) | 0,30 (p = 0,683) |

Với hội nghị, ρ đạt **0,78 (p = 0,200)** cho Hit@3 và **-0,60 (p = 0,350)** cho MRR. Ba LLM cùng Hit@3 nên thứ tự ở đầu bảng phân biệt rất ít. Hai hệ số trái dấu cho thấy kết luận phụ thuộc chỉ số. Không nên diễn giải hệ số âm là bằng chứng trích xuất tốt làm giảm chất lượng gợi ý.

Chưa có hệ số nào ở trên đạt p < 0,05. F1 có xu hướng đi cùng BF4 rõ hơn BO4 trên hai encoder dense, nhưng chưa đủ bằng chứng dùng F1 thay cho đánh giá trực tiếp.

### 2. Lỗi có làm tụt hạng và vì sao khoảng cách điểm nhỏ?

**Thiếu thông tin khi xếp hạng.** Với BF4 của Sentence-BERT, 80% điểm đến từ Full và 20% từ khía cạnh mục tiêu. Nếu bài mốc thiếu Dataset, cả hai thành phần đều dùng Full. Trong 28 truy vấn Dataset, 21–24 truy vấn rơi vào trường hợp này tùy LLM. Điều này giúp giải thích khoảng cách Dataset chỉ 0,0016 giữa năm LLM với SBERT. Một bài có thể không đề cập bộ dữ liệu. Không thể coi mọi trường trống là lỗi.

**Lỗi đối chiếu được với Gold.** Phân tích lỗi tập trung vào 60 bài có nhãn Gold ở phía ứng viên. Trong 60 bài × 5 khía cạnh × 5 LLM, có 1.471/1.500 trường trùng nội dung giữa lần chạy Exp A và Exp B. Đây là kiểm tra tính nhất quán giữa hai lần chạy, chưa phải tỷ lệ đúng so với Gold. Trên phần khớp, khi so cùng ứng viên liên quan, bài mốc và khía cạnh, nhóm mô hình trích dư ý với SBERT tụt hạng 11 lần và tăng hạng 10 lần so với nhóm khớp chuẩn. Nhóm chỉ thiếu ý tụt 6, hòa 3 và tăng 5 lần. Mẫu nhỏ và cả hai phía đều đổi theo LLM nên chưa tách được tác động riêng của lỗi ứng viên.

**Kiểm chứng từ hội nghị.** Với nguồn đã kiểm duyệt và trọng số đều, bù bằng Full đạt Hit@3 là 55,36%, so với 49,40% khi chuẩn hóa lại trên phần có dữ liệu và 48,21% khi gán 0. Đây là bằng chứng chính sách xử lý thiếu ảnh hưởng đến ranking ở thiết lập này. Tỷ lệ bù 30,14–33,56% của năm LLM so với 15% của Silver chưa đủ để quy toàn bộ chênh lệch giữa các LLM cho lỗi trích xuất.

### 3. Thời gian chạy có đi cùng chất lượng cao hơn?

Qwen4B có thời gian Exp A ghi nhận thấp nhất (3,29 giờ) nhưng BO4 chỉ kém Qwen8B khoảng 0,0011. Qwen14B có thời gian cao nhất (5,79 giờ) và MRR hội nghị cao nhất, đồng thời có Hit@3 thấp nhất ở cấu hình khóa. Trong các lượt chạy này, mô hình chạy lâu nhất không đồng thời dẫn đầu tất cả chỉ số.

Thời gian lấy từ trường `wall_seconds_this_invocation` hoặc `wall_seconds` trong log Exp A. Các lượt chạy có thể khác phần cứng, số GPU và phạm vi công việc. Đây là số liệu mô tả, chưa đủ để so sánh chi phí suy luận mỗi bài hoặc kết luận mô hình nào tiết kiệm nhất.

### 4. Liệu F1 có phản ánh chất lượng gợi ý tốt hơn khi tăng vai trò của khía cạnh?

Nếu trọng số Full lớn làm mờ khác biệt giữa các LLM, giảm trọng số này có thể làm khoảng cách điểm tăng. Câu hỏi quan trọng hơn là liệu mô hình có F1 cao hơn có tận dụng được phần trọng số tăng thêm hay không. Exp B thử năm mức trọng số Full, giữ nguyên tỷ lệ bên trong phần khía cạnh và chính sách bù. Bảng ghi khoảng cách nDCG@10 giữa năm LLM. Cột cuối là trọng số đã chọn trên DEV và khoảng cách tương ứng.

| Cấu hình | 0% | 25% | 50% | 75% | 100% | Gốc |
|---|---:|---:|---:|---:|---:|---:|
| SBERT BO4 | 0,0484 | 0,0339 | 0,0123 | 0,0105 | 0 | 90% · 0,0023 |
| SBERT BF4 | 0,0294 | 0,0275 | 0,0149 | 0,0042 | 0 | 80% · 0,0064 |
| SPECTER2 BO4 | 0,0174 | 0,0173 | 0,0251 | 0,0138 | 0 | 80% · 0,0058 |
| SPECTER2 BF4 | 0,0335 | 0,0237 | 0,0113 | 0,0049 | 0 | 80% · 0,0053 |
| TF-IDF BO4 | 0,0638 | 0,0468 | 0,0344 | 0,0206 | 0,0077 | 70% · 0,0200 |
| TF-IDF BF4 | 0,0095 | 0,0114 | 0,0177 | 0,0078 | 0,0056 | 70% · 0,0054 |

Nhóm lấy mẫu bootstrap ghép cặp theo bài mốc, với 2.000 lượt cho Stage 1 và 10.000 lượt cho so sánh hai LLM dẫn đầu ở Stage 2 và phân tích độ nhạy. Khi so độ nhạy, nhóm tính lại điểm cao nhất và thấp nhất của năm LLM trong từng mẫu. Ở 0%, cặp thiếu thông tin vẫn được bù bằng Full. Ở 100%, hai encoder dense cho cùng kết quả theo công thức, còn TF-IDF học IDF riêng theo nguồn. So 0% với 75% giúp kiểm tra khi facet vẫn tham gia. Khoảng cách giảm ở 6/6 cấu hình, với 4/6 khoảng bootstrap 95% của mức giảm nằm hoàn toàn trên 0.

**Độ nhạy khác với khả năng dự báo.** Với SBERT BF4, giảm Full từ 75% xuống 0% làm khoảng cách tăng từ 0,0042 lên 0,0294, nhưng tương quan với F1 giảm từ 0,90 xuống 0,30. Lựa chọn LLM ảnh hưởng nhiều hơn đến điểm mà thứ tự hiệu quả lại ít giống thứ tự F1 hơn.

**Chuyển trọng số từ Silver sang LLM.** Khi lấy trung bình năm LLM, trọng số gốc đạt mức cao nhất ở 3/6 cấu hình. Ba cấu hình còn lại cách mức cao nhất từ 0,0013 đến 0,0056. Khi xét riêng 30 tổ hợp, chênh lệch lớn nhất là 0,0098. Điều này ủng hộ dùng chung trọng số trong phép so sánh hiện tại. Lưới thử trên TEST chỉ phục vụ phân tích, chưa đánh giá lợi ích tối ưu riêng cho từng LLM hay chuyển nguyên trọng số giữa hai tác vụ.

## Thảo luận và giới hạn

**Hai cách đánh giá đặt ra hai yêu cầu khác nhau.** F1 thưởng cho việc tìm đúng các ý có trong nhãn chuẩn. Xếp hạng thưởng cho việc đưa ứng viên phù hợp lên đầu. Chẳng hạn, nhận diện đúng tên một phương pháp phổ biến có thể tăng F1 nhưng ít giúp phân biệt các ứng viên nếu nhiều bài cùng dùng phương pháp đó. Đây là một cơ chế khả dĩ. Thí nghiệm chưa đo trực tiếp tính phân biệt của từng ý.

**Phạm vi của bằng chứng.** Các so sánh theo từng loại lỗi và các phép thử độ nhạy dùng lại tập TEST nên mang tính khám phá. Với năm LLM, thay đổi thứ hạng của một mô hình cũng có thể làm hệ số tương quan biến động mạnh. Khoảng tin cậy chứa 0 không chứng minh hai mô hình tương đương. Kết quả về hội nghị phản ánh khả năng tìm lại nơi đã đăng, không đo xác suất được nhận bài. Thời gian chạy chỉ cung cấp bối cảnh vận hành.

## Kết luận

Kết quả rõ nhất là lợi ích của việc kết hợp khía cạnh mục tiêu với ngữ cảnh chung khi người đọc chỉ định nhu cầu. Với gợi ý tổng thể và hội nghị, lựa chọn encoder, cách gộp điểm và tiêu chí đánh giá đều ảnh hưởng đến thứ tự LLM. Khi chọn mô hình, nên xác định trước mục tiêu cần tối ưu, chẳng hạn có hội nghị đúng trong ba gợi ý đầu hay đưa hội nghị đó lên vị trí cao nhất có thể.

Các phân tích theo mô hình và loại lỗi mang tính khám phá, chưa hiệu chỉnh đa so sánh. Qwen8B ghép 1.236 bài ban đầu và 2.974 bài bổ sung từ hai lượt chạy. Kết luận giới hạn trong năm mô hình, các tập dữ liệu và cấu hình đã khảo sát.

## Nguồn đối chiếu

- [Đề cương và bốn RQ](../paper-and-conference-recommendation-experiments/docs/PAPER_STRUCTURE_SHARED_FACET_WEIGHTS_2026-10-23.md)
- [Exp A · chỉ số năm mô hình](../paper-and-conference-recommendation-experiments/data/exp_a/final/results/llm_experiment_metrics.csv) và [log theo mô hình](../paper-and-conference-recommendation-experiments/data/exp_a/final/results)
- [Exp B · báo cáo hai giai đoạn](../paper-and-conference-recommendation-experiments/data/exp_b/multifacet_v1/results/Bao_cao_tong_hop_Exp_B.md), [phân tích lỗi](../paper-and-conference-recommendation-experiments/data/exp_b/multifacet_v1/results/stage2/extraction_errors.csv) và [độ nhạy](../paper-and-conference-recommendation-experiments/data/exp_b/multifacet_v1/results/stage2/sensitivity/Report.md)
- [Conference · thiết kế](../paper-and-conference-recommendation-experiments/docs/CONFERENCE_GUIDE.md) và [bản PDF người dùng cung cấp, trang 2–5, Bảng 2–4](<C:/Users/khai/Downloads/Association_for_Computational_Linguistics__ACL__conference (1).pdf>). Đường dẫn PDF ở máy cục bộ. Bảng kết quả chính đã được ghi lại trong báo cáo.

### Nguồn dữ liệu và phương pháp

- [Chọn Gold400](../paper-and-conference-recommendation-experiments/data/exp_a/ground_truth/gold_review/manifest.json) · [ID chia tập Exp A](../paper-and-conference-recommendation-experiments/data/exp_a/final/reference/splits.json) · [Cấu hình huấn luyện](../paper-and-conference-recommendation-experiments/data/exp_a/final/reference/settings.json)
- [Quy trình Validated Silver do tác giả cung cấp](<C:/Users/khai/Downloads/README.md>) (tệp cục bộ) · [Điều phối kiểm tra](../paper-and-conference-recommendation-experiments/data/exp_b/data_preparation/run_pipeline.py) · [Báo cáo audit Gold](../paper-and-conference-recommendation-experiments/data/exp_b/data_preparation/evaluation/audit_evaluation_report.json) · [Rà soát sau hợp nhất](../paper-and-conference-recommendation-experiments/data/exp_b/data_preparation/output/human_review_recheck_report.json) · [Chất lượng Silver](../paper-and-conference-recommendation-experiments/data/exp_b/data_preparation/output/data_quality_report.json)
- [Chọn bài mốc](../paper-and-conference-recommendation-experiments/data/exp_b/ground_truth_generation_v2/output/query_selection_report.json) · [Điều kiện chấm từng truy vấn](../paper-and-conference-recommendation-experiments/data/exp_b/multifacet_v1/releases/reviewed_20261214/evaluation_queries.json) · [Kiểm tra bằng chứng](../paper-and-conference-recommendation-experiments/data/exp_b/ground_truth_generation_v2/reviewed/semantic_audit_20261214/deep_followup/summary.json)
- [Ánh xạ hội nghị](../paper-and-conference-recommendation-experiments/data/conference_recommendation_dataset/Report_dataset.md) · [Chia theo năm](../paper-and-conference-recommendation-experiments/data/conference_recommendation_dataset/5_mapping_reviewed/splits/temporal_2015_2016_2019/manifest.json) · [Tập Conference sau lọc](../paper-and-conference-recommendation-experiments/data/conference_recommendation_dataset/5_mapping_reviewed/splits/temporal_2015_2016_2019_clean_validated_silver_v1/manifest.json)
- [Dữ liệu Stage 2 dùng chung](../paper-and-conference-recommendation-experiments/data/shared_facets/manifest.json) · [Quy trình sinh năm nguồn](../paper-and-conference-recommendation-experiments/data/exp_a/final/kaggle_data_preparation_E2E/README.md)
