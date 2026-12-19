# Exp B · Độ nhạy với trọng số Title + Abstract

Mỗi ô ghi khoảng cách giữa điểm cao nhất và thấp nhất của 5 LLM, sau dấu / là điểm trung bình. BO4 dùng nDCG@10, BF4 lấy trung bình đều trên 5 facet. Gốc là cấu hình đã khóa trên DEV.

| Encoder | Ranking | 0% | 25% | 50% | 75% | 100% | Gốc |
|---|---|---:|---:|---:|---:|---:|---:|
|sentence-bert|BO4|0.0484 / 0.6412|0.0339 / 0.6674|0.0123 / 0.6899|0.0105 / 0.7042|0.0000 / 0.6975|0.0023 / 0.7008|
|sentence-bert|BF4|0.0294 / 0.3864|0.0275 / 0.4601|0.0149 / 0.5164|0.0042 / 0.5321|0.0000 / 0.5283|0.0064 / 0.5349|
|tfidf|BO4|0.0638 / 0.3251|0.0468 / 0.3466|0.0344 / 0.3730|0.0206 / 0.3711|0.0077 / 0.3641|0.0200 / 0.3738|
|tfidf|BF4|0.0095 / 0.2317|0.0114 / 0.2469|0.0177 / 0.2780|0.0078 / 0.3201|0.0056 / 0.2956|0.0054 / 0.3145|
|specter2|BO4|0.0174 / 0.5626|0.0173 / 0.6017|0.0251 / 0.6338|0.0138 / 0.6429|0.0000 / 0.6463|0.0058 / 0.6450|
|specter2|BF4|0.0335 / 0.3389|0.0237 / 0.4296|0.0113 / 0.4929|0.0049 / 0.5169|0.0000 / 0.5132|0.0053 / 0.5177|

## So sánh 0% với 75%

Δ dương khi khoảng cách giữa 5 LLM nhỏ hơn ở 75%. Khoảng 95% mô tả biến thiên qua 10.000 mẫu bootstrap ghép cặp theo 35 bài mốc, seed 42, tính lại max và min trên từng mẫu. Hai cột cuối đo khoảng cách ngay trên từng truy vấn rồi lấy trung bình. Với BF4, tính trung bình theo từng facet trước khi lấy macro.

|Encoder|Phương pháp|Δ khoảng cách|Khoảng 95%|Theo truy vấn 0%|Theo truy vấn 75%|
|---|---|---:|---:|---:|---:|
|sentence-bert|BO4|+0.0379|[+0.0142, +0.0738]|0.1493|0.0521|
|sentence-bert|BF4|+0.0252|[+0.0064, +0.0519]|0.2111|0.0765|
|tfidf|BO4|+0.0433|[+0.0015, +0.0903]|0.1628|0.0710|
|tfidf|BF4|+0.0017|[-0.0067, +0.0254]|0.1416|0.0929|
|specter2|BO4|+0.0036|[-0.0045, +0.0592]|0.2025|0.0616|
|specter2|BF4|+0.0286|[+0.0073, +0.0603]|0.2236|0.0739|

## Kiểm tra và giới hạn

Đối chiếu 3015 điểm nDCG@10 ở trọng số gốc với Stage 2. Sai lệch tuyệt đối lớn nhất là 0.

Giữ nguyên trọng số tương đối của các facet BO4, chính sách fallback và nhãn TEST. BO4 dùng alpha, BF4 dùng beta. Trọng số gốc BO4/BF4 lần lượt là 90/80% với Sentence-BERT, 80/80% với SPECTER2 và 70/70% với TF-IDF.

0% vẫn có fallback về Title + Abstract khi thiếu facet. 100% là đối chứng cơ học cho dense encoder. TF-IDF học IDF trên toàn bộ văn bản của từng nguồn nên điểm Full có thể khác nhau. So sánh 0% với 75% tránh dùng mốc 100% để lập luận về khả năng giảm độ nhạy.

Đây là phân tích khám phá trên TEST, không chọn lại trọng số. Khoảng bootstrap chưa hiệu chỉnh đa so sánh. Xem summary.csv để tra từng extractor, từng facet và từng mức.

## Kết luận

Từ 0% đến 75%, khoảng cách giảm trong cả 6 cấu hình. Bốn khoảng bootstrap của mức giảm nằm hoàn toàn trên 0, gồm cả hai phương pháp Sentence-BERT, TF-IDF BO4 và SPECTER2 BF4. SPECTER2 BO4 và TF-IDF BF4 có khoảng cách lớn nhất ở 50%. Vì vậy mức giảm không đồng đều giữa các encoder và phương pháp.

Với Sentence-BERT BF4 ở 75%, khoảng cách giữa các điểm macro là 0,0042 nhưng trung bình khoảng cách trên từng truy vấn là 0,0765. Điểm tổng hợp gần nhau vẫn có thể đi kèm khác biệt trên từng bài mốc. Phân tích này đo biến động nDCG, chưa đo độ trùng danh sách top 10.