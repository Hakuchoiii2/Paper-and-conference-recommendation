# Exp B Stage 2 · Phân tích theo khía cạnh và fallback

35 bài mốc TEST, mỗi bài có 4.209 ứng viên. BF4 có 35 Problem, 35 Task, 34 Method, 28 Dataset và 34 Contribution. Macro là trung bình đều của năm điểm, nên Dataset vẫn chiếm 20%. BO4 có 35 truy vấn. Silver là nguồn đối chiếu, nhãn chấm điểm là relevance đã review.

## Hai cơ chế khác nhau

Cờ fallback_used là thuộc tính của bản ghi đầu ra trích xuất. Bản ghi có cờ vẫn có thể có văn bản. Fallback khi xếp hạng xảy ra nếu một trong hai phía không có biểu diễn facet dùng được. Khi đó BF4 dùng điểm title + abstract cho cả cặp. Nếu bài mốc thiếu facet, cả 4.209 cặp đều quay về điểm này. TF-IDF còn có thể mất văn bản không sinh token. Tỷ lệ cặp được đối chiếu với mask của encoder và log ranking cho từng truy vấn.

|Nguồn|Cờ trên 4.210 bài|Cờ trên 35 mốc|Problem|Task|Method|Dataset|Contribution|
|---|---:|---:|---:|---:|---:|---:|---:|
|silver|—|—|0.64% (0)|6.13% (0)|6.25% (0)|48.13% (0)|4.11% (0)|
|Gemma9B|12|1|65.04% (15)|2.93% (1)|6.71% (2)|97.11% (24)|10.27% (3)|
|Llama8B|334|1|55.02% (12)|0.76% (0)|4.81% (1)|95.18% (22)|4.97% (1)|
|Qwen14B|42|0|64.04% (15)|3.78% (1)|6.01% (1)|97.57% (24)|7.07% (2)|
|Qwen4B|250|5|66.56% (15)|0.97% (0)|8.41% (2)|97.94% (24)|4.26% (1)|
|Qwen8B|216|1|62.94% (14)|0.02% (0)|0.90% (0)|93.57% (21)|0.38% (0)|

Mỗi ô facet ghi phần trăm cặp fallback của hai encoder dense, trong ngoặc là số mốc thiếu facet trên tập đủ điều kiện. Silver không có cờ tương đương.

## Kết quả và kiểm tra độ nhạy

Mỗi ô điểm ghi nDCG@10 và chênh lệch so với Silver. Dòng Full chỉ dùng title + abstract. Với TF-IDF, dòng Full dùng IDF của Silver, còn phép tính gain trong CSV dùng đúng IDF của từng nguồn.

Bảng thứ hai đo thay đổi khi ép mọi cặp có ít nhất một bài gắn cờ fallback_used về điểm title + abstract, giữ nguyên tập ứng viên. Giá trị âm nghĩa là ép về văn bản gốc làm giảm điểm. Đây là can thiệp giả lập ở bước chấm điểm, không tái tạo đầu ra nếu lần trích xuất ban đầu thành công. Với encoder dense dùng điểm BO1 Stage 1 cùng checkpoint, với TF-IDF tính lại từ cùng corpus và facet của từng nguồn. Trên truy vấn BF4 hoàn toàn thiếu facet, nDCG@10 khớp điểm Full tới sai số dưới 1e-12.

### sentence-bert

|Nguồn|Problem|Task|Method|Dataset|Contribution|Macro BF4|BO4|
|---|---:|---:|---:|---:|---:|---:|---:|
|silver|0.6048|0.6431|0.4874|0.3769|0.6381|0.5501|0.6925|
|Gemma9B|0.5832 (-0.0216)|0.6469 (+0.0038)|0.4852 (-0.0023)|0.3488 (-0.0281)|0.6241 (-0.0140)|0.5376 (-0.0124)|0.7006 (+0.0080)|
|Llama8B|0.5723 (-0.0325)|0.6313 (-0.0118)|0.4918 (+0.0044)|0.3473 (-0.0296)|0.6135 (-0.0246)|0.5312 (-0.0188)|0.7001 (+0.0076)|
|Qwen14B|0.5811 (-0.0237)|0.6315 (-0.0116)|0.4957 (+0.0083)|0.3488 (-0.0281)|0.6121 (-0.0260)|0.5338 (-0.0162)|0.7000 (+0.0074)|
|Qwen4B|0.5833 (-0.0215)|0.6410 (-0.0021)|0.4847 (-0.0028)|0.3472 (-0.0297)|0.6213 (-0.0168)|0.5355 (-0.0146)|0.7011 (+0.0086)|
|Qwen8B|0.5937 (-0.0110)|0.6379 (-0.0052)|0.4873 (-0.0002)|0.3483 (-0.0286)|0.6149 (-0.0231)|0.5364 (-0.0136)|0.7022 (+0.0097)|
|Full|0.5921|0.6243|0.4552|0.3463|0.6234|0.5283|0.6975|

Thay đổi sau khi ép cặp có cờ về điểm Full

|Nguồn|Problem|Task|Method|Dataset|Contribution|Macro BF4|BO4|
|---|---:|---:|---:|---:|---:|---:|---:|
|Gemma9B|+0.0000|+0.0000|-0.0002|+0.0000|-0.0014|-0.0003|+0.0000|
|Llama8B|-0.0031|-0.0077|-0.0193|-0.0002|-0.0147|-0.0090|-0.0014|
|Qwen14B|+0.0000|+0.0000|-0.0007|+0.0000|+0.0001|-0.0001|+0.0000|
|Qwen4B|-0.0037|-0.0182|-0.0068|+0.0000|-0.0060|-0.0069|-0.0015|
|Qwen8B|-0.0042|-0.0094|-0.0036|-0.0001|-0.0047|-0.0044|-0.0013|

Phân rã chênh lệch với Silver. Hai cột đầu cộng lại bằng chênh lệch toàn tập. Mỗi nhóm dùng tổng chênh lệch chia cho số truy vấn toàn facet. Cột cuối chỉ giữ các bài mốc không có cờ ở cả năm LLM.

|Nguồn|Facet|Mốc thiếu|Mốc có|Δ trên mốc không cờ (n)|
|---|---|---:|---:|---:|
|Gemma9B|problem|-0.0012|-0.0204|-0.0170 (27)|
|Gemma9B|task|+0.0057|-0.0019|-0.0101 (27)|
|Gemma9B|method|-0.0004|-0.0019|-0.0040 (27)|
|Gemma9B|dataset|-0.0291|+0.0010|-0.0305 (23)|
|Gemma9B|contribution|-0.0008|-0.0131|-0.0195 (26)|
|Llama8B|problem|-0.0047|-0.0278|-0.0255 (27)|
|Llama8B|task|+0.0000|-0.0118|-0.0154 (27)|
|Llama8B|method|+0.0012|+0.0031|+0.0038 (27)|
|Llama8B|dataset|-0.0283|-0.0013|-0.0326 (23)|
|Llama8B|contribution|-0.0006|-0.0240|-0.0221 (26)|
|Qwen14B|problem|-0.0006|-0.0231|-0.0157 (27)|
|Qwen14B|task|-0.0007|-0.0109|-0.0211 (27)|
|Qwen14B|method|+0.0012|+0.0070|+0.0028 (27)|
|Qwen14B|dataset|-0.0291|+0.0010|-0.0305 (23)|
|Qwen14B|contribution|-0.0036|-0.0224|-0.0240 (26)|
|Qwen4B|problem|-0.0006|-0.0208|-0.0124 (27)|
|Qwen4B|task|+0.0000|-0.0021|-0.0201 (27)|
|Qwen4B|method|+0.0025|-0.0053|-0.0080 (27)|
|Qwen4B|dataset|-0.0291|-0.0006|-0.0324 (23)|
|Qwen4B|contribution|-0.0030|-0.0137|-0.0143 (26)|
|Qwen8B|problem|-0.0006|-0.0105|+0.0001 (27)|
|Qwen8B|task|+0.0000|-0.0052|-0.0170 (27)|
|Qwen8B|method|+0.0000|-0.0002|-0.0049 (27)|
|Qwen8B|dataset|-0.0240|-0.0046|-0.0310 (23)|
|Qwen8B|contribution|+0.0000|-0.0231|-0.0226 (26)|

### specter2

|Nguồn|Problem|Task|Method|Dataset|Contribution|Macro BF4|BO4|
|---|---:|---:|---:|---:|---:|---:|---:|
|silver|0.5896|0.6014|0.4229|0.3920|0.5904|0.5192|0.6475|
|Gemma9B|0.5774 (-0.0121)|0.6006 (-0.0008)|0.4391 (+0.0161)|0.3755 (-0.0165)|0.6029 (+0.0126)|0.5191 (-0.0001)|0.6473 (-0.0002)|
|Llama8B|0.5969 (+0.0074)|0.5819 (-0.0194)|0.4390 (+0.0161)|0.3680 (-0.0240)|0.5954 (+0.0050)|0.5163 (-0.0030)|0.6485 (+0.0010)|
|Qwen14B|0.5911 (+0.0015)|0.5921 (-0.0093)|0.4397 (+0.0168)|0.3795 (-0.0125)|0.5933 (+0.0029)|0.5191 (-0.0001)|0.6428 (-0.0047)|
|Qwen4B|0.5951 (+0.0055)|0.5725 (-0.0289)|0.4438 (+0.0208)|0.3803 (-0.0116)|0.5808 (-0.0096)|0.5145 (-0.0048)|0.6439 (-0.0036)|
|Qwen8B|0.5942 (+0.0046)|0.5932 (-0.0082)|0.4380 (+0.0151)|0.3744 (-0.0176)|0.5991 (+0.0087)|0.5198 (+0.0005)|0.6427 (-0.0048)|
|Full|0.5800|0.5894|0.4146|0.3771|0.6052|0.5132|0.6463|

Thay đổi sau khi ép cặp có cờ về điểm Full

|Nguồn|Problem|Task|Method|Dataset|Contribution|Macro BF4|BO4|
|---|---:|---:|---:|---:|---:|---:|---:|
|Gemma9B|+0.0000|-0.0025|+0.0001|+0.0000|+0.0000|-0.0005|-0.0008|
|Llama8B|+0.0033|-0.0050|-0.0060|+0.0001|-0.0032|-0.0022|+0.0018|
|Qwen14B|+0.0000|+0.0003|-0.0001|+0.0000|-0.0000|+0.0000|+0.0005|
|Qwen4B|+0.0009|+0.0053|-0.0047|-0.0000|+0.0084|+0.0020|+0.0001|
|Qwen8B|-0.0076|-0.0034|-0.0081|-0.0013|-0.0037|-0.0048|-0.0059|

Phân rã chênh lệch với Silver. Hai cột đầu cộng lại bằng chênh lệch toàn tập. Mỗi nhóm dùng tổng chênh lệch chia cho số truy vấn toàn facet. Cột cuối chỉ giữ các bài mốc không có cờ ở cả năm LLM.

|Nguồn|Facet|Mốc thiếu|Mốc có|Δ trên mốc không cờ (n)|
|---|---|---:|---:|---:|
|Gemma9B|problem|-0.0052|-0.0069|-0.0214 (27)|
|Gemma9B|task|-0.0048|+0.0040|+0.0022 (27)|
|Gemma9B|method|+0.0005|+0.0156|+0.0175 (27)|
|Gemma9B|dataset|-0.0163|-0.0002|-0.0146 (23)|
|Gemma9B|contribution|+0.0027|+0.0099|+0.0121 (26)|
|Llama8B|problem|-0.0096|+0.0170|-0.0061 (27)|
|Llama8B|task|+0.0000|-0.0194|-0.0179 (27)|
|Llama8B|method|+0.0017|+0.0144|+0.0236 (27)|
|Llama8B|dataset|-0.0157|-0.0083|-0.0241 (23)|
|Llama8B|contribution|+0.0000|+0.0050|+0.0022 (26)|
|Qwen14B|problem|-0.0147|+0.0163|-0.0088 (27)|
|Qwen14B|task|-0.0013|-0.0080|-0.0046 (27)|
|Qwen14B|method|+0.0017|+0.0151|+0.0184 (27)|
|Qwen14B|dataset|-0.0163|+0.0038|-0.0098 (23)|
|Qwen14B|contribution|+0.0038|-0.0009|-0.0060 (26)|
|Qwen4B|problem|-0.0147|+0.0202|-0.0019 (27)|
|Qwen4B|task|+0.0000|-0.0289|-0.0226 (27)|
|Qwen4B|method|+0.0031|+0.0177|+0.0220 (27)|
|Qwen4B|dataset|-0.0163|+0.0047|-0.0088 (23)|
|Qwen4B|contribution|+0.0038|-0.0134|-0.0136 (26)|
|Qwen8B|problem|-0.0145|+0.0192|-0.0071 (27)|
|Qwen8B|task|+0.0000|-0.0082|-0.0079 (27)|
|Qwen8B|method|+0.0000|+0.0151|+0.0229 (27)|
|Qwen8B|dataset|-0.0138|-0.0038|-0.0160 (23)|
|Qwen8B|contribution|+0.0000|+0.0087|+0.0026 (26)|

### tfidf

|Nguồn|Problem|Task|Method|Dataset|Contribution|Macro BF4|BO4|
|---|---:|---:|---:|---:|---:|---:|---:|
|silver|0.3966|0.3623|0.3581|0.3700|0.3182|0.3611|0.4058|
|Gemma9B|0.3105 (-0.0861)|0.4019 (+0.0396)|0.3236 (-0.0345)|0.2473 (-0.1228)|0.3026 (-0.0156)|0.3172 (-0.0439)|0.3861 (-0.0197)|
|Llama8B|0.2910 (-0.1057)|0.3651 (+0.0029)|0.3501 (-0.0081)|0.2469 (-0.1232)|0.3059 (-0.0123)|0.3118 (-0.0493)|0.3703 (-0.0355)|
|Qwen14B|0.3057 (-0.0910)|0.3746 (+0.0123)|0.3235 (-0.0347)|0.2468 (-0.1233)|0.3200 (+0.0018)|0.3141 (-0.0470)|0.3783 (-0.0275)|
|Qwen4B|0.2912 (-0.1054)|0.3637 (+0.0015)|0.3523 (-0.0058)|0.2483 (-0.1217)|0.3186 (+0.0004)|0.3148 (-0.0462)|0.3680 (-0.0378)|
|Qwen8B|0.2835 (-0.1131)|0.3682 (+0.0060)|0.3488 (-0.0094)|0.2393 (-0.1307)|0.3331 (+0.0149)|0.3146 (-0.0464)|0.3661 (-0.0397)|
|Full|0.3508|0.3295|0.2790|0.2164|0.3340|0.3019|0.3687|

Thay đổi sau khi ép cặp có cờ về điểm Full

|Nguồn|Problem|Task|Method|Dataset|Contribution|Macro BF4|BO4|
|---|---:|---:|---:|---:|---:|---:|---:|
|Gemma9B|+0.0004|-0.0042|-0.0058|+0.0000|-0.0039|-0.0027|-0.0007|
|Llama8B|-0.0005|-0.0544|-0.0679|+0.0000|-0.0572|-0.0360|-0.0176|
|Qwen14B|-0.0008|-0.0138|-0.0049|+0.0000|-0.0075|-0.0054|-0.0040|
|Qwen4B|+0.0093|-0.0148|-0.0284|+0.0000|-0.0341|-0.0136|-0.0021|
|Qwen8B|+0.0202|-0.0324|-0.0645|-0.0051|-0.0737|-0.0311|-0.0148|

Phân rã chênh lệch với Silver. Hai cột đầu cộng lại bằng chênh lệch toàn tập. Mỗi nhóm dùng tổng chênh lệch chia cho số truy vấn toàn facet. Cột cuối chỉ giữ các bài mốc không có cờ ở cả năm LLM.

|Nguồn|Facet|Mốc thiếu|Mốc có|Δ trên mốc không cờ (n)|
|---|---|---:|---:|---:|
|Gemma9B|problem|-0.0267|-0.0594|-0.0708 (27)|
|Gemma9B|task|+0.0026|+0.0370|+0.0421 (27)|
|Gemma9B|method|+0.0050|-0.0395|-0.0584 (27)|
|Gemma9B|dataset|-0.1276|+0.0048|-0.1282 (23)|
|Gemma9B|contribution|+0.0141|-0.0297|-0.0254 (26)|
|Llama8B|problem|-0.0440|-0.0617|-0.0803 (27)|
|Llama8B|task|+0.0000|+0.0029|+0.0015 (27)|
|Llama8B|method|+0.0003|-0.0083|-0.0184 (27)|
|Llama8B|dataset|-0.1027|-0.0205|-0.1309 (23)|
|Llama8B|contribution|-0.0001|-0.0121|-0.0221 (26)|
|Qwen14B|problem|-0.0452|-0.0458|-0.0686 (27)|
|Qwen14B|task|+0.0035|+0.0088|+0.0084 (27)|
|Qwen14B|method|+0.0003|-0.0349|-0.0502 (27)|
|Qwen14B|dataset|-0.1280|+0.0047|-0.1288 (23)|
|Qwen14B|contribution|-0.0036|+0.0054|+0.0071 (26)|
|Qwen4B|problem|-0.0453|-0.0601|-0.0805 (27)|
|Qwen4B|task|+0.0000|+0.0015|+0.0090 (27)|
|Qwen4B|method|+0.0031|-0.0090|-0.0346 (27)|
|Qwen4B|dataset|-0.1237|+0.0020|-0.1269 (23)|
|Qwen4B|contribution|-0.0023|+0.0027|+0.0079 (26)|
|Qwen8B|problem|-0.0395|-0.0736|-0.0923 (27)|
|Qwen8B|task|+0.0000|+0.0060|-0.0007 (27)|
|Qwen8B|method|+0.0000|-0.0094|-0.0280 (27)|
|Qwen8B|dataset|-0.1120|-0.0187|-0.1380 (23)|
|Qwen8B|contribution|+0.0000|+0.0149|+0.0232 (26)|

## Diễn giải theo từng facet

**Dataset.** Silver có văn bản cho cả 28 mốc, còn LLM chỉ có 4–7. Chỉ 4 mốc có Dataset ở cả 6 nguồn. Trên Sentence-BERT, mức tăng trung bình của năm LLM so với Full chỉ 0,0018, so với 0,0306 của Silver. Gemma9B mất 0,0291 ở nhóm thiếu và bù 0,0010 ở nhóm có. Tác động này vẫn thấy khi loại mốc có cờ. Với TF-IDF, Silver tăng 0,1537 so với Full, còn LLM trung bình chỉ tăng 0,0334. Đây là nơi khác biệt về độ phủ thể hiện rõ nhất.

Ví dụ P000558 chỉ mô tả ứng dụng Japanese Kana-Kanji conversion, không định danh bộ dữ liệu trong abstract. Silver ghi “Japanese Kana-Kanji conversion dataset”, cả năm LLM ghi NOT_MENTIONED. Sentence-BERT đạt 0,2942 với Silver và 0,1246 với cả năm LLM. Nhãn suy ra từ ngữ cảnh có thể giúp truy hồi mà không chứng minh tính chính xác của trích xuất. Cần kiểm tra thủ công nhiều trường hợp trước khi khái quát.

**Problem.** Trên Sentence-BERT, phần giảm chủ yếu đến từ các mốc vẫn có văn bản. Với Llama8B, nhóm thiếu đóng góp −0,0047 và nhóm có −0,0278. Nhóm có vẫn gặp ứng viên trống. Tỷ lệ fallback thấp hơn các LLM khác không bảo đảm Llama8B xếp hạng tốt hơn. Cần kiểm tra cách diễn đạt vấn đề, độ cụ thể và lệch thang điểm giữa cosine facet và cosine Full.

**Task.** Cả năm LLM vượt Silver với TF-IDF, Gemma9B tăng 0,0396. Với Sentence-BERT chỉ Gemma9B vượt Silver, còn SPECTER2 không nguồn nào vượt. Độ phủ cao giúp giữ tín hiệu, nhưng có thể từ khóa tác vụ hữu ích hơn với so khớp từ vựng. Chưa đo trực tiếp độ trùng từ.

**Method.** Cả năm LLM tăng 0,0151–0,0208 so với Silver trên SPECTER2, dẫn đầu là Qwen4B. Lợi thế trung bình vẫn là +0,0209 khi loại mốc có cờ. Cùng nguồn trên TF-IDF đều thấp hơn Silver. Khả năng mã hóa tên kỹ thuật và biến thể diễn đạt là giả thuyết cần kiểm tra.

**Contribution.** Qwen8B chỉ fallback 0,38% cặp nhưng Sentence-BERT vẫn thấp hơn Silver 0,0231. Cả năm LLM thấp hơn Silver với encoder này. Cần kiểm tra facet có giữ được kết quả, điều kiện và mức cải thiện hay chỉ tóm tắt mục tiêu. SPECTER2 cho thấy điểm cao hơn Silver vẫn có thể thấp hơn Full.

## Lập luận cho bài báo

BO4 và BF4 phản ứng khác nhau với độ phủ. Với Sentence-BERT, BO4 dành 90% cho Full và 4% cho Dataset. Khi Dataset thiếu, phần 4% này quay về Full. BO4 Silver đạt 0,6925, Full đạt 0,6975 và Qwen8B đạt 0,7022. Vì vậy chỉ khoảng 0,0048 là phần vượt Full. BF4 phụ thuộc trực tiếp vào facet được hỏi. Không nên diễn giải mức tăng BO4 như bằng chứng LLM trích xuất tốt hơn Silver. BO4 TF-IDF chỉ dùng Problem và Task, Dataset không có trọng số trực tiếp. BO4 SPECTER2 chỉ dùng Task, Dataset và Contribution.

Đề xuất viết trong phần Discussion

> Trên tập TEST, hiệu quả thay nguồn facet thay đổi theo khía cạnh và encoder. Với Sentence-BERT, cả năm nguồn LLM đạt điểm tổng thể cao hơn Silver nhưng điểm macro theo khía cạnh thấp hơn. Riêng Dataset, 21–24 trong 28 truy vấn dùng hoàn toàn độ tương đồng tiêu đề và tóm tắt. Phân rã theo truy vấn cho thấy phần lớn chênh lệch Dataset nằm ở nhóm này. Ngược lại, trên Problem, phần lớn chênh lệch xuất hiện khi bài mốc đã có mô tả. Kết quả gợi ý cần đánh giá đồng thời độ phủ, nội dung được trích xuất và cách tích hợp điểm khi thiếu thông tin.

Giới hạn. Phân nhóm theo độ phủ là quan sát, độ khó truy vấn có thể khác nhau. Các khoảng bootstrap 95% trong facet_audit.csv lấy mẫu lại bài mốc theo cặp 10.000 lần, seed 42, chưa hiệu chỉnh đa so sánh. Không dùng thứ tự trên TEST để chọn cấu hình rồi coi đó là xác nhận độc lập. Qwen8B ghép hai lần chạy. Nên kiểm tra nhãn Dataset tường minh và suy diễn độc lập với relevance, thử cách xử lý thiếu trên DEV rồi đánh giá lại trên tập giữ riêng.

## Dữ liệu đi kèm

[Bảng theo facet](facet_audit.csv) có chênh lệch với Silver, khoảng bootstrap, thắng/hòa/thua, tỷ lệ cờ trong top 10, gain so với Full, thay đổi khi che bản ghi có cờ và nhóm mốc đủ facet ở mọi nguồn. [Bảng theo truy vấn](query_audit.csv) có tỷ lệ fallback dạng 0–1. Với BO4, fallback là trung bình trên năm facet kể cả facet trọng số 0, missing không áp dụng. Chạy lại bằng audit.py trong thư mục stage 2 với numpy và scikit-learn.