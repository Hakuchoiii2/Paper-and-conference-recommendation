# Bản thảo chuẩn bài báo: Phần phụ trách nhánh khuyến nghị hội nghị

## 3.2. Các tập đánh giá (phần nhánh hội nghị)

Để bảo đảm tính khách quan và khả năng truy vết cho bài toán khuyến nghị hội nghị, dữ liệu đánh giá được xây dựng từ kho chung gồm 4.210 bản ghi tiêu đề và tóm tắt chuẩn hóa của toàn dự án, kết hợp với quy trình kiểm định nhãn nơi công bố phiên bản thứ năm. Ở bước khởi tạo, tập dữ liệu khớp hội nghị ban đầu gồm 1.144 bài báo gắn với 446 chuỗi tên nơi công bố thô. Chúng tôi nối từng bản ghi về đầy đủ thông tin gốc gồm tên hội nghị, tên tạp chí, tiêu đề, họ tác giả, mã ACL Anthology và mã định danh đối tượng số DOI, sau đó đối chiếu chéo trực tiếp với các cơ sở dữ liệu thư mục chuẩn gồm ACL Anthology, Crossref, DBLP và trang lưu trữ của nhà xuất bản. Quy trình này xử lý có hệ thống các nguồn nhiễu phổ biến như tên viết tắt trùng lặp, chuỗi tên đổi qua các năm, hội nghị tổ chức liên kết và tình trạng trường tên tạp chí chứa tên kỷ yếu hội thảo chuyên đề. Về nguyên tắc phân loại, hệ thống chỉ giữ lại các bài báo thuộc chương trình hội nghị chính, tách riêng hội thảo chuyên đề, trình diễn hệ thống, bài hướng dẫn và bài tổng quan nhiệm vụ chung ra khỏi tập đích, đồng thời giữ nguyên định danh hội nghị liên kết khi đã có trong danh mục. Toàn bộ 1.144 bài được đối chiếu theo quy tắc đồng thuận siêu dữ liệu nguồn và phân xử bổ sung có dẫn chứng cho 188 trường hợp phức tạp; kết quả cuối cùng chốt được 1.090 bài báo đã xác minh tại 163 hội nghị hoặc hội nghị liên kết, gồm 956 bài chốt bằng đồng thuận tự động và 134 bài bằng phân xử có nguồn, loại 36 bài ngoài phạm vi và tách 18 bài chưa đủ căn cứ.

Trên nền 1.090 bài báo đã chuẩn hóa nhãn, chúng tôi áp dụng bộ chia theo thời gian nghiêm ngặt dựa trên năm xuất bản gốc để mô phỏng đúng bối cảnh khuyến nghị thực tế khi hệ thống chỉ được tiếp cận các công trình quá khứ. Các bài báo xuất bản đến hết năm 2015 được đưa vào tập lịch sử, còn các bài từ năm 2016 đến năm 2019 được đưa vào tập kiểm thử, tuyệt đối không suy đoán năm từ nguồn ngoài và không lấy mẫu cân bằng nhân tạo. Nhằm bảo đảm mỗi hội nghị ứng viên có đủ mật độ lịch sử tối thiểu và ít nhất một mẫu kiểm chứng trong tương lai, danh mục được lọc còn đúng 30 hội nghị thỏa điều kiện có tổng cộng ít nhất 5 bài, tối thiểu 3 bài lịch sử và tối thiểu 1 bài kiểm thử. Theo quy mô số bài lịch sử của từng hội nghị, danh mục 30 hội nghị được phân tầng tự nhiên thành ba nhóm: nhóm lớn có từ 20 bài lịch sử trở lên gồm 8 hội nghị với 433 bài lịch sử và 119 bài kiểm thử; nhóm vừa có từ 5 đến 19 bài lịch sử gồm 16 hội nghị với 147 bài lịch sử và 40 bài kiểm thử; và nhóm nhỏ có tối đa 4 bài lịch sử gồm 6 hội nghị với 22 bài lịch sử và 9 bài kiểm thử.

Nhằm triệt tiêu hoàn toàn nguy cơ rò rỉ dữ liệu giữa các thực nghiệm trong dự án, chúng tôi thực hiện kiểm soát hai lớp. Trước hết, hai tập lịch sử và kiểm thử được rà soát để bảo đảm không trùng lặp mã bài báo, tiêu đề hay tóm tắt chuẩn hóa. Quan trọng hơn, toàn bộ tập kiểm thử hội nghị gồm 186 bài ban đầu được đối chiếu trực tiếp với tập huấn luyện và tập thẩm định của khối trích xuất thuộc Thí nghiệm A, qua đó loại bỏ hoàn toàn 18 bài kiểm thử bị trùng gồm 15 bài trùng tập huấn luyện và 3 bài trùng tập thẩm định. Bộ dữ liệu sạch cuối cùng của nhánh hội nghị gồm 602 bài lịch sử đến hết năm 2015 và 168 bài kiểm thử từ năm 2016 đến năm 2019 trên 30 hội nghị, gắn kết với nguồn khía cạnh đã kiểm duyệt cho giai đoạn đầu tiên (trong đó số bài có khía cạnh tương ứng trên tập lịch sử và kiểm thử là 602 và 168 cho vấn đề, 584 và 167 cho nhiệm vụ, 591 và 164 cho phương pháp, 378 và 93 cho dữ liệu, cùng 597 và 166 cho đóng góp). Phần tiếp theo trình bày phương pháp xếp hạng và các kết quả đối chứng thực nghiệm trên bộ dữ liệu sạch này.

---

## 6. Khuyến nghị hội nghị khoa học

### 6.1 và 6.2. Phương pháp và đối chứng

#### 6.1.1. Thiết kế hai giai đoạn và cách dựng kho lịch sử

Để đồng bộ hoàn toàn với giao thức xếp hạng đa khía cạnh của Thí nghiệm B, nhánh khuyến nghị hội nghị được tổ chức theo quy trình hai giai đoạn có kiểm soát nhằm tách bạch việc đánh giá biểu diễn đầu vào khỏi tác động của bộ trích xuất. Ở giai đoạn thứ nhất, cả 602 bài lịch sử lẫn 168 bài kiểm thử đều sử dụng chung nguồn khía cạnh đã kiểm duyệt với độ phủ trung bình năm khía cạnh đạt 91,43% trên tập lịch sử và 90,24% trên tập kiểm thử. Văn bản nguyên bản của mỗi bài được tạo bằng cách ghép trực tiếp tiêu đề và tóm tắt, trong khi mỗi khía cạnh chỉ mã hóa phần nội dung khái niệm đã trích xuất để bảo đảm đồng nhất định dạng với các nguồn trích xuất thô.

Ở giai đoạn thứ hai, nhằm khắc phục hạn chế của thiết lập chỉ thay bộ trích xuất ở phía truy vấn vốn dễ gây thiên vị đồng nhất phong cách khi cố định kho lịch sử bằng một mô hình duy nhất, chúng tôi thay thế đồng bộ cả 602 bài lịch sử lẫn 168 bài kiểm thử bằng đầu ra trích xuất thô của từng mô hình trong năm mô hình ngôn ngữ lớn từ Thí nghiệm A gồm Gemma2 9B, Qwen3 8B, Llama3.1 8B, Qwen3 14B và Qwen3 4B. Cách tiếp cận này cho phép đo lường trung thực tác động toàn hệ thống của từng bộ trích xuất khi vận hành độc lập mà không có bước hậu kiểm thủ công.

#### 6.1.2. Đối chứng biểu diễn đầu vào, xử lý khía cạnh thiếu và hàm tổng hợp điểm

Tại tầng đối sánh giữa một bản thảo truy vấn và một bài báo lịch sử, chúng tôi tính độ tương đồng trên tiêu đề và tóm tắt nguyên bản song song với độ tương đồng trên từng khía cạnh trong năm khía cạnh gồm vấn đề, nhiệm vụ, phương pháp, dữ liệu và đóng góp. Khi một trong hai bài thiếu một khía cạnh hoặc khía cạnh đó rỗng từ vựng đối với biểu diễn thưa, chính sách chuẩn của giao thức thay thế kênh khuyết đó bằng chính điểm tương đồng của tiêu đề và tóm tắt nguyên bản, gọi là cơ chế bù điểm bằng toàn văn. Bốn biến thể biểu diễn đầu vào được đặt trong thế đối chứng trực tiếp: tiêu đề và tóm tắt nguyên bản dùng làm mốc so sánh; năm khía cạnh trọng số đều gán 0,20 cho mỗi khía cạnh; năm khía cạnh tối ưu trọng số sử dụng tổ hợp tuyến tính tìm trên lưới 1.001 cấu hình trọng số với bước nhảy 0,1; và kết hợp toàn văn và khía cạnh pha trộn tuyến tính điểm toàn văn với điểm năm khía cạnh qua hệ số trộn trên 11.011 tổ hợp. Tại giai đoạn một, biến thể kết hợp đóng vai trò trần kiểm chứng tính bổ trợ; sang giai đoạn hai, chúng tôi báo cáo song song cấu hình kết hợp đã khóa cùng hai cấu hình thuần khía cạnh tối ưu trọng số và trọng số đều để cô lập ảnh hưởng của văn bản toàn văn khỏi chất lượng trích xuất.

Nhằm mở hộp đen cơ chế đằng sau biểu diễn năm khía cạnh, chúng tôi thực hiện thêm hai phép đối chứng bổ trợ trên cùng kho vector đã mã hóa: thay chính sách bù điểm bằng toàn văn bằng quy tắc tái chuẩn hóa mẫu số động chỉ tính trung bình trên tập khía cạnh cùng có mặt, và quy tắc gán không cho khía cạnh thiếu với mẫu số cố định bằng 1,0; đồng thời khóa cứng bộ trọng số tối ưu mới từ Thí nghiệm B mang sang nhánh hội nghị để kiểm chứng sự lệch pha mục tiêu giữa hai tác vụ. Từ ma trận điểm cặp bài báo, hệ thống gộp điểm từng bài trước lên 30 hội nghị ứng viên qua bốn hàm tổng hợp điểm: cộng điểm nhóm gần nhất, trọng số hàm mũ, chuẩn hóa theo tần suất hội nghị và trung bình đại diện mỗi hội nghị.

#### 6.1.3. Cấu hình không gian biểu diễn, giao thức tham số cố định và thước đo

Thực nghiệm chạy song song trên ba không gian biểu diễn gồm biểu diễn thưa theo tần số từ chuẩn hóa đơn vị, Sentence BERT 768 chiều chuẩn hóa đơn vị, và SPECTER2 768 chiều chuẩn hóa đơn vị có nạp bộ thích ứng chuyên biệt và lấy biểu diễn tại vị trí đầu chuỗi. Để bảo đảm phép đối chứng giữa ba không gian biểu diễn, bốn biến thể đầu vào và bốn hàm tổng hợp điểm hoàn toàn công bằng và chỉ thay đổi duy nhất yếu tố đang khảo sát, toàn bộ 48 tổ hợp ở giai đoạn một đều sử dụng **cùng một bộ siêu tham số cố định** gồm số láng giềng k bằng 30, tham số nhiệt độ bằng 0,05, số mũ chuẩn hóa tần suất bằng 0,5 và số bài đại diện mỗi hội nghị bằng 3. Riêng bộ trọng số năm khía cạnh của biến thể tối ưu trọng số cùng hệ số trộn của biến thể kết hợp được chọn qua thẩm định chéo phân tầng năm phần trên 602 bài lịch sử với hạt giống cố định trước khi đánh giá một lần duy nhất trên 168 bài kiểm thử. Trong lượt chạy khóa cho giai đoạn hai, cấu hình được chọn là sự kết hợp giữa SPECTER2 và biểu diễn kết hợp toàn văn với khía cạnh có hệ số trộn 0,3, trọng số năm khía cạnh gồm 0,1 cho vấn đề, 0,4 cho nhiệm vụ, 0,0 cho phương pháp, 0,5 cho dữ liệu và 0,0 cho đóng góp, đạt Hit@3 thẩm định chéo là 63,13%. Hệ thống đánh giá bằng các chỉ số Hit@1, Hit@3, Hit@5, MRR, Macro Hit@3 trên 30 hội nghị, Tail Hit@3 trên 9 bài thuộc 6 hội nghị hiếm mẫu, và tỷ lệ đúng cụm ngành ở vị trí đầu trong bốn cụm lĩnh vực khoa học máy tính.

---

### 6.3. Kết quả và phân tích

Mục này trình bày kết quả thực nghiệm và phân tích nhân quả theo bốn bước liên hoàn: xác thực tổng thể trên tập khía cạnh đã kiểm duyệt dưới bộ siêu tham số cố định (Mục 6.3.1), kiểm tra độ bền khi thay thế đồng bộ năm mô hình trích xuất thô (Mục 6.3.2), mở hộp đen chính sách khuyết khía cạnh và chuyển giao trọng số (Mục 6.3.3), và phân rã ranh giới ứng dụng theo cụm ngành cùng quy mô hội nghị (Mục 6.3.4).

#### 6.3.1. Xác thực tổng thể trên tập khía cạnh đã kiểm duyệt

Bảng 6.1 tổng hợp đầy đủ 48 tổ hợp (3 không gian biểu diễn, 4 biến thể biểu diễn đầu vào và 4 hàm tổng hợp điểm) trên 168 bài kiểm thử sạch dưới cùng một bộ siêu tham số cố định (k = 30, tau = 0,05, p = 0,5, m = 3).

**Bảng 6.1.** Hiệu năng xếp hạng hội nghị giai đoạn một cho toàn bộ 48 tổ hợp trên 168 bài kiểm thử sạch sử dụng tập khía cạnh đã kiểm duyệt dưới bộ siêu tham số cố định chung (k = 30, tau = 0,05, p = 0,5, m = 3).

| Không gian biểu diễn | Biểu diễn đầu vào | Hàm tổng hợp điểm | Hit@1 | Hit@3 | Hit@5 | MRR | Macro Hit@3 |
|---|---|---|---:|---:|---:|---:|---:|
| TF IDF | Tiêu đề và tóm tắt nguyên bản | Cộng điểm nhóm gần nhất | 19,05% | **48,81%** | 61,31% | 0,3838 | 25,54% |
| TF IDF | Tiêu đề và tóm tắt nguyên bản | Trọng số hàm mũ | **22,62%** | 46,43% | 60,71% | **0,3936** | 27,70% |
| TF IDF | Tiêu đề và tóm tắt nguyên bản | Chuẩn hóa theo tần suất hội nghị | 16,67% | 37,50% | 52,38% | 0,3427 | **30,87%** |
| TF IDF | Tiêu đề và tóm tắt nguyên bản | Trung bình đại diện mỗi hội nghị | 16,67% | 43,45% | 59,52% | 0,3599 | 27,59% |
| TF IDF | Năm khía cạnh trọng số đều | Cộng điểm nhóm gần nhất | 19,64% | 47,02% | 60,12% | 0,3788 | 18,33% |
| TF IDF | Năm khía cạnh trọng số đều | Trọng số hàm mũ | 19,05% | 41,67% | 58,93% | 0,3748 | 17,21% |
| TF IDF | Năm khía cạnh trọng số đều | Chuẩn hóa theo tần suất hội nghị | 14,29% | 36,90% | 51,19% | 0,3251 | 22,43% |
| TF IDF | Năm khía cạnh trọng số đều | Trung bình đại diện mỗi hội nghị | 17,86% | 42,86% | 61,31% | 0,3658 | 20,62% |
| TF IDF | Năm khía cạnh tối ưu trọng số | Cộng điểm nhóm gần nhất | 20,83% | 46,43% | **61,90%** | 0,3867 | 19,43% |
| TF IDF | Năm khía cạnh tối ưu trọng số | Trọng số hàm mũ | 19,05% | 42,86% | 58,33% | 0,3631 | 19,91% |
| TF IDF | Năm khía cạnh tối ưu trọng số | Chuẩn hóa theo tần suất hội nghị | 16,67% | 37,50% | 52,38% | 0,3382 | 26,12% |
| TF IDF | Năm khía cạnh tối ưu trọng số | Trung bình đại diện mỗi hội nghị | 20,24% | 43,45% | 60,12% | 0,3699 | 20,22% |
| TF IDF | Kết hợp toàn văn và khía cạnh | Cộng điểm nhóm gần nhất | 18,45% | 48,21% | **61,90%** | 0,3828 | 23,35% |
| TF IDF | Kết hợp toàn văn và khía cạnh | Trọng số hàm mũ | 19,64% | 45,83% | 57,74% | 0,3738 | 24,29% |
| TF IDF | Kết hợp toàn văn và khía cạnh | Chuẩn hóa theo tần suất hội nghị | 17,26% | 39,29% | 52,38% | 0,3447 | 30,31% |
| TF IDF | Kết hợp toàn văn và khía cạnh | Trung bình đại diện mỗi hội nghị | 16,67% | 44,64% | 58,93% | 0,3505 | 24,85% |
| Sentence BERT | Tiêu đề và tóm tắt nguyên bản | Cộng điểm nhóm gần nhất | 25,60% | **58,93%** | **74,40%** | 0,4558 | 35,13% |
| Sentence BERT | Tiêu đề và tóm tắt nguyên bản | Trọng số hàm mũ | 26,79% | 55,36% | 70,83% | 0,4524 | 39,72% |
| Sentence BERT | Tiêu đề và tóm tắt nguyên bản | Chuẩn hóa theo tần suất hội nghị | 23,81% | 45,24% | 66,07% | 0,4132 | 42,27% |
| Sentence BERT | Tiêu đề và tóm tắt nguyên bản | Trung bình đại diện mỗi hội nghị | **28,57%** | 54,17% | 72,62% | **0,4661** | 37,94% |
| Sentence BERT | Năm khía cạnh trọng số đều | Cộng điểm nhóm gần nhất | 26,79% | 56,55% | 67,86% | 0,4533 | 29,51% |
| Sentence BERT | Năm khía cạnh trọng số đều | Trọng số hàm mũ | 25,60% | 57,74% | 69,05% | 0,4503 | 36,47% |
| Sentence BERT | Năm khía cạnh trọng số đều | Chuẩn hóa theo tần suất hội nghị | 26,79% | 50,00% | 67,26% | 0,4419 | 36,45% |
| Sentence BERT | Năm khía cạnh trọng số đều | Trung bình đại diện mỗi hội nghị | 27,98% | 56,55% | 70,24% | 0,4596 | 34,84% |
| Sentence BERT | Năm khía cạnh tối ưu trọng số | Cộng điểm nhóm gần nhất | 21,43% | 53,57% | 69,64% | 0,4214 | 28,71% |
| Sentence BERT | Năm khía cạnh tối ưu trọng số | Trọng số hàm mũ | 21,43% | 48,81% | 70,24% | 0,4088 | 32,06% |
| Sentence BERT | Năm khía cạnh tối ưu trọng số | Chuẩn hóa theo tần suất hội nghị | 18,45% | 44,05% | 60,71% | 0,3730 | 35,47% |
| Sentence BERT | Năm khía cạnh tối ưu trọng số | Trung bình đại diện mỗi hội nghị | 24,40% | 50,00% | 70,83% | 0,4322 | 31,73% |
| Sentence BERT | Kết hợp toàn văn và khía cạnh | Cộng điểm nhóm gần nhất | 25,00% | 55,95% | 72,02% | 0,4505 | 32,36% |
| Sentence BERT | Kết hợp toàn văn và khía cạnh | Trọng số hàm mũ | 25,00% | 51,19% | 70,24% | 0,4394 | 35,36% |
| Sentence BERT | Kết hợp toàn văn và khía cạnh | Chuẩn hóa theo tần suất hội nghị | 20,83% | 46,43% | 63,10% | 0,3978 | **43,60%** |
| Sentence BERT | Kết hợp toàn văn và khía cạnh | Trung bình đại diện mỗi hội nghị | 27,98% | 50,60% | 71,43% | 0,4538 | 33,47% |
| SPECTER2 | Tiêu đề và tóm tắt nguyên bản | Cộng điểm nhóm gần nhất | 25,00% | **55,36%** | **72,02%** | 0,4511 | 32,40% |
| SPECTER2 | Tiêu đề và tóm tắt nguyên bản | Trọng số hàm mũ | 25,60% | 54,76% | **72,02%** | 0,4512 | 32,50% |
| SPECTER2 | Tiêu đề và tóm tắt nguyên bản | Chuẩn hóa theo tần suất hội nghị | 25,00% | 51,79% | 68,45% | 0,4362 | 47,75% |
| SPECTER2 | Tiêu đề và tóm tắt nguyên bản | Trung bình đại diện mỗi hội nghị | **29,76%** | 54,17% | 71,43% | **0,4758** | 41,27% |
| SPECTER2 | Năm khía cạnh trọng số đều | Cộng điểm nhóm gần nhất | 23,21% | **55,36%** | 67,86% | 0,4339 | 30,41% |
| SPECTER2 | Năm khía cạnh trọng số đều | Trọng số hàm mũ | 23,21% | **55,36%** | 67,86% | 0,4359 | 30,41% |
| SPECTER2 | Năm khía cạnh trọng số đều | Chuẩn hóa theo tần suất hội nghị | 19,05% | 50,60% | 67,26% | 0,3980 | 39,87% |
| SPECTER2 | Năm khía cạnh trọng số đều | Trung bình đại diện mỗi hội nghị | 29,17% | 51,79% | **72,02%** | 0,4686 | 29,56% |
| SPECTER2 | Năm khía cạnh tối ưu trọng số | Cộng điểm nhóm gần nhất | 22,02% | **55,36%** | 69,05% | 0,4262 | 30,05% |
| SPECTER2 | Năm khía cạnh tối ưu trọng số | Trọng số hàm mũ | 22,02% | **55,36%** | 69,05% | 0,4255 | 30,83% |
| SPECTER2 | Năm khía cạnh tối ưu trọng số | Chuẩn hóa theo tần suất hội nghị | 25,00% | 47,02% | 63,69% | 0,4140 | 39,59% |
| SPECTER2 | Năm khía cạnh tối ưu trọng số | Trung bình đại diện mỗi hội nghị | 22,02% | 47,62% | 69,05% | 0,4144 | 29,74% |
| SPECTER2 | Kết hợp toàn văn và khía cạnh | Cộng điểm nhóm gần nhất | 28,57% | 52,98% | 70,24% | 0,4659 | 29,98% |
| SPECTER2 | Kết hợp toàn văn và khía cạnh | Trọng số hàm mũ | 27,98% | 53,57% | 70,24% | 0,4618 | 30,49% |
| SPECTER2 | Kết hợp toàn văn và khía cạnh | Chuẩn hóa theo tần suất hội nghị | 24,40% | 54,17% | 67,86% | 0,4311 | **47,94%** |
| SPECTER2 | Kết hợp toàn văn và khía cạnh | Trung bình đại diện mỗi hội nghị | 25,60% | 50,60% | 70,83% | 0,4472 | 32,52% |

Dưới điều kiện kiểm soát chặt cùng một bộ siêu tham số, Bảng 6.1 thiết lập bốn quy luật thực nghiệm rõ rệt. Trước hết, chuyển từ biểu diễn thưa TF IDF sang hai không gian ngữ nghĩa dày Sentence BERT và SPECTER2 tạo bước nhảy từ 7 đến 10 điểm phần trăm ở Hit@3 và tăng gần gấp đôi Macro Hit@3, xác nhận rằng các bài báo cùng hội nghị thường diễn đạt nhiệm vụ và phương pháp bằng nhiều từ vựng khác nhau vượt quá khả năng khớp từ khóa rời rạc. Thứ hai, biểu diễn tiêu đề và tóm tắt nguyên bản vẫn giữ mức đỉnh vững chắc ở cả hai không gian ngữ nghĩa dày (58,93% Hit@3 trên Sentence BERT; 29,76% Hit@1 và 0,4758 MRR trên SPECTER2), song biến thể năm khía cạnh trọng số đều bám đuổi cực sát và vượt lên trước ở ba trên bốn hàm tổng hợp của Sentence BERT (57,74% so với 55,36% ở trọng số hàm mũ; 56,55% so với 54,17% ở trung bình đại diện mỗi hội nghị; 50,00% so với 45,24% ở chuẩn hóa theo tần suất hội nghị), đồng thời hòa đúng mức đỉnh 55,36% Hit@3 trên SPECTER2.

Thứ ba, đối chiếu theo bốn hàm tổng hợp điểm cho thấy hai cơ chế cân bằng quy mô hoạt động đối lập nhưng bổ trợ: hàm trung bình đại diện mỗi hội nghị đẩy độ chính xác vị trí đầu tiên và MRR lên đỉnh (0,4661 trên Sentence BERT; 0,4758 trên SPECTER2) vì tránh được sự lấn át về số lượng bài lịch sử của các hội nghị lớn, trong khi hàm chuẩn hóa theo tần suất hội nghị chấp nhận đánh đổi vài điểm phần trăm Hit@3 tổng thể để nâng Macro Hit@3 lên mức cao nhất (43,60% trên Sentence BERT; 47,94% trên SPECTER2). Cuối cùng, cả biến thể năm khía cạnh tối ưu trọng số lẫn biến thể kết hợp toàn văn với khía cạnh tuy thắng trên thẩm định chéo nhưng khi sang tập kiểm thử lại không vượt được năm khía cạnh trọng số đều, chứng tỏ việc dò lưới trọng số quá mịn (1.001 đến 11.011 tổ hợp) trên 602 bài lịch sử dễ gây lạc quan quá mức trên thẩm định chéo. Những quan sát này dẫn trực tiếp sang phép kiểm tra độ bền ở Mục 6.3.2 khi thay thế tập khía cạnh đã kiểm duyệt bằng năm mô hình trích xuất thô.

#### 6.3.2. Đánh giá thay thế đồng bộ năm mô hình ngôn ngữ lớn ở giai đoạn hai

**Bảng 6.2.** Hiệu năng xếp hạng hội nghị giai đoạn hai trên không gian SPECTER2 (cố định hàm trọng số hàm mũ với k = 30, tau = 0,05) khi thay thế đồng bộ cả 602 bài lịch sử và 168 bài kiểm thử bằng từng mô hình trích xuất thô, sắp giảm dần theo Macro F1 tại Bảng 2 của Thí nghiệm A.

| Nguồn trích xuất | Micro F1 / Macro F1 (%) | Tỷ lệ bù toàn văn (%) | Kết hợp khóa chuẩn (H@1 / H@3 / MRR / Macro) | Năm khía cạnh tối ưu (H@1 / H@3 / MRR / Macro) | Năm khía cạnh trọng số đều (H@1 / H@3 / MRR / Macro) |
|---|---:|---:|---|---|---|
| Tập đã kiểm duyệt (Mốc sạch) | Không áp dụng | **15,00%** | **27,98%** / 53,57% / **0,4618** / 30,49% | 22,02% / 55,36% / 0,4255 / 30,83% | 23,21% / **55,36%** / 0,4359 / **30,41%** |
| Gemma2 9B (Thô) | **68,18 / 70,39** | 32,22% | 26,19% / **54,17%** / 0,4504 / **32,17%** | 23,81% / 53,57% / 0,4362 / 30,18% | 28,57% / 54,17% / 0,4620 / 27,90% |
| Qwen3 8B (Thô) | 66,73 / 67,67 | 31,53% | 25,00% / **54,17%** / 0,4449 / 31,18% | 22,02% / **58,33%** / 0,4300 / 32,36% | 25,60% / 54,17% / 0,4434 / 27,95% |
| Qwen3 14B (Thô) | 63,67 / 65,62 | 31,32% | **26,79%** / 52,38% / **0,4535** / 30,22% | 22,62% / 54,17% / 0,4299 / 31,35% | 25,60% / 53,57% / 0,4449 / 27,18% |
| Llama3.1 8B (Thô) | 64,51 / 65,28 | **30,14%** | 25,00% / **54,17%** / 0,4487 / 31,87% | **25,60%** / 53,57% / **0,4405** / **33,05%** | 23,21% / 53,57% / 0,4301 / 28,45% |
| Qwen3 4B (Thô) | 60,99 / 62,93 | 33,56% | 25,60% / 53,57% / 0,4516 / 30,35% | 23,21% / 54,76% / 0,4329 / 26,36% | **29,17%** / 53,57% / **0,4630** / 27,21% |

![Hình 2: Đối chiếu Macro F1 của Thí nghiệm A với Hit@3 và MRR nhánh Hội nghị của 5 mô hình ngôn ngữ lớn](figures/fig2_gd2_expa_vs_conf.png)

Kết quả tại Bảng 6.2 chỉ ra hai cơ chế chi phối sự truyền dẫn chất lượng từ Thí nghiệm A sang xếp hạng hội nghị. Thứ nhất, dưới cấu hình kết hợp khóa chuẩn có trộn 30% điểm toàn văn, hiệu năng của cả năm mô hình co cụm cực sát (52,38% đến 54,17% Hit@3; 0,4449 đến 0,4535 MRR) do lớp đệm toàn văn che phủ khác biệt chất lượng giữa các bộ trích xuất. Thứ hai, khi tách bỏ lớp đệm toàn văn sang năm khía cạnh trọng số đều hoặc tối ưu trọng số, mô hình dẫn đầu Thí nghiệm A là Gemma2 9B đạt 28,57% Hit@1 và 0,4620 MRR, nhưng mô hình có F1 thấp nhất là Qwen3 4B vẫn đạt 29,17% Hit@1 và 0,4630 MRR ở trọng số đều cũng như 54,76% Hit@3 ở tối ưu trọng số. Nguyên nhân trực tiếp nằm ở tỷ lệ bù điểm toàn văn: cả năm nguồn trích xuất thô đều kích hoạt cơ chế bù điểm trên 30,14% đến 33,56% số ô khía cạnh (gấp đôi mức 15,00% của tập đã kiểm duyệt), riêng Qwen3 4B khuyết khía cạnh dữ liệu tới 79,2% bài kiểm thử nên tỷ lệ bù lên tới 33,56%. Việc lấp đầy một phần ba số ô khuyết bằng điểm toàn văn đã nâng đỡ mô hình yếu về trích xuất, đòi hỏi bước mở hộp đen cơ chế tại Mục 6.3.3.

#### 6.3.3. Mở hộp đen cơ chế: chính sách khuyết khía cạnh và chuyển giao trọng số từ Thí nghiệm B

**Bảng 6.3.** Đối chứng chính sách xử lý khía cạnh thiếu và kiểm chứng chuyển giao bộ trọng số tối ưu từ Thí nghiệm B mới trên không gian SPECTER2 dùng hàm trọng số hàm mũ (k = 30, tau = 0,05).

| Nhóm kiểm chứng | Cấu hình kiểm chứng | $\mathbf{w} = (w_P, w_T, w_M, w_D, w_C)$ | Hit@1 | Hit@3 | Hit@5 | MRR | Macro Hit@3 |
|---|---|---|---:|---:|---:|---:|---:|
| Xử lý khía cạnh thiếu trên trọng số đều | Bù điểm bằng toàn văn ($F_i \leftarrow G$, 15,0% bù) | (0,2; 0,2; 0,2; 0,2; 0,2) | **23,21%** | **55,36%** | 67,86% | **0,4359** | **30,41%** |
| Xử lý khía cạnh thiếu trên trọng số đều | Tái chuẩn hóa mẫu số động ($\sum_{i \in V} w_i$) | (0,2; 0,2; 0,2; 0,2; 0,2) | 20,83% | 49,40% | 65,48% | 0,4096 | 25,45% |
| Xử lý khía cạnh thiếu trên trọng số đều | Gán $0$ cho khía cạnh thiếu (Mẫu số $1{,}0$) | (0,2; 0,2; 0,2; 0,2; 0,2) | 22,02% | 48,21% | **68,45%** | 0,4116 | 20,74% |
| Xử lý khía cạnh thiếu trên trọng số tối ưu | Bù điểm bằng toàn văn ($F_i \leftarrow G$, 15,0% bù) | (0,0; 0,5; 0,0; 0,4; 0,1) | **22,02%** | **55,36%** | **69,05%** | **0,4255** | **30,83%** |
| Xử lý khía cạnh thiếu trên trọng số tối ưu | Tái chuẩn hóa mẫu số động ($\sum_{i \in V} w_i$) | (0,0; 0,5; 0,0; 0,4; 0,1) | 20,24% | 48,81% | 65,48% | 0,3985 | 26,58% |
| Xử lý khía cạnh thiếu trên trọng số tối ưu | Gán $0$ cho khía cạnh thiếu (Mẫu số $1{,}0$) | (0,0; 0,5; 0,0; 0,4; 0,1) | 20,83% | 48,21% | 67,86% | 0,3978 | 17,13% |
| Chuyển giao trọng số từ Thí nghiệm B | Trọng số khóa từ Thí nghiệm B mới | (0,3; 0,3; 0,0; 0,2; 0,2) | 22,02% | 52,38% | **70,24%** | 0,4221 | 29,87% |
| Chuyển giao trọng số từ Thí nghiệm B | Trọng số tối ưu cho Hội nghị | (0,0; 0,5; 0,0; 0,4; 0,1) | 22,02% | **55,36%** | 69,05% | 0,4255 | **30,83%** |
| Chuyển giao trọng số từ Thí nghiệm B | Trọng số đều năm khía cạnh | (0,2; 0,2; 0,2; 0,2; 0,2) | **23,21%** | **55,36%** | 67,86% | **0,4359** | 30,41% |

Số liệu phần kiểm chứng xử lý khía cạnh thiếu tại Bảng 6.3 xác nhận vai trò then chốt của cơ chế bù điểm bằng toàn văn: khi tắt bù điểm để chạy biểu diễn thuần khía cạnh 100% theo quy tắc tái chuẩn hóa mẫu số động, Hit@3 sụt giảm đồng loạt 5,96 điểm phần trăm trên trọng số đều (55,36% xuống 49,40%) và 6,55 điểm phần trăm trên tối ưu trọng số (55,36% xuống 48,81%), còn gán không cho khía cạnh thiếu giảm xuống 48,21% và kéo Macro Hit@3 rơi xuống 20,74% và 17,13%. Kết quả này giải thích trọn vẹn việc các mô hình độ phủ thấp vẫn giữ hạng ở Bảng 6.2. Song song đó, phần kiểm chứng chuyển giao trọng số từ Thí nghiệm B tái khẳng định hiện tượng lệch pha mục tiêu giữa hai tác vụ: bộ trọng số tối ưu của Thí nghiệm B đặt 0,3 vào vấn đề đạt 52,38% Hit@3 (kém 2,98 điểm phần trăm so với trọng số tối ưu hội nghị và trọng số đều cùng đạt 55,36%), dù vẫn đạt Hit@5 cao nhất ở mức 70,24% nhờ mở rộng độ phủ danh sách gợi ý dài.

#### 6.3.4. Phân rã ranh giới ứng dụng theo cụm ngành và quy mô hội nghị

**Bảng 6.4.** Phân rã hiệu năng giai đoạn một (dùng hàm trọng số hàm mũ với k = 30, tau = 0,05) theo vùng nhập nhằng cùng cụm ngành so với khác cụm ngành, và theo ba tầng quy mô nhóm lớn (119 bài), nhóm vừa (40 bài), nhóm nhỏ (9 bài).

| Không gian biểu diễn | Biểu diễn đầu vào | Cùng cụm ngành (H@1 / H@3 / MRR) | Khác cụm ngành (H@1 / H@3 / MRR) | Disc Hit@1 | Head Hit@3 | Mid Hit@3 | Tail Hit@3 |
|---|---|---|---|---:|---:|---:|---:|
| Sentence BERT | Tiêu đề và tóm tắt nguyên bản | 22,35% / 60,00% / 0,4377 | **31,33%** / 50,60% / **0,4675** | **77,38%** | 63,87% | 40,00% | **11,11%** |
| Sentence BERT | Năm khía cạnh trọng số đều | **25,88%** / **63,53%** / **0,4743** | 25,30% / **51,81%** / 0,4258 | 75,60% | **66,39%** | **45,00%** | 0,00% |
| Sentence BERT | Năm khía cạnh tối ưu trọng số | 22,35% / 51,76% / 0,4329 | 20,48% / 45,78% / 0,3840 | 71,43% | 57,14% | 35,00% | 0,00% |
| Sentence BERT | Kết hợp toàn văn và khía cạnh | 22,35% / 52,94% / 0,4327 | 27,71% / 49,40% / 0,4464 | **77,38%** | 59,66% | 37,50% | 0,00% |
| SPECTER2 | Tiêu đề và tóm tắt nguyên bản | 22,12% / 54,81% / 0,4310 | **31,25%** / 54,69% / **0,4840** | **79,17%** | 64,71% | **37,50%** | 0,00% |
| SPECTER2 | Năm khía cạnh trọng số đều | 20,19% / **55,77%** / 0,4216 | 28,12% / 54,69% / 0,4591 | 74,40% | **69,75%** | 25,00% | 0,00% |
| SPECTER2 | Năm khía cạnh tối ưu trọng số | 20,19% / 53,85% / 0,4159 | 25,00% / **57,81%** / 0,4412 | 75,60% | **69,75%** | 25,00% | 0,00% |
| SPECTER2 | Kết hợp toàn văn và khía cạnh | **25,96%** / 52,88% / **0,4550** | **31,25%** / 54,69% / 0,4730 | 77,38% | 66,39% | 27,50% | 0,00% |

Bảng 6.4 xác lập ranh giới ứng dụng rõ nét giữa hai phương thức biểu diễn. Trên Sentence BERT, tại vùng nhập nhằng cùng cụm ngành (85 bài), năm khía cạnh trọng số đều vượt tiêu đề và tóm tắt nguyên bản trên cả ba chỉ số: 63,53% so với 60,00% Hit@3, 25,88% so với 22,35% Hit@1 và 0,4743 so với 0,4377 MRR, đồng thời vượt ở cả nhóm lớn (66,39% so với 63,87%) lẫn nhóm vừa (45,00% so với 40,00%). Trên SPECTER2, sự phân cực theo quy mô thể hiện rõ: tại nhóm hội nghị lớn (119 bài), biểu diễn năm khía cạnh đạt 69,75% Hit@3, vượt 5,04 điểm phần trăm so với mức 64,71% của tiêu đề và tóm tắt nguyên bản; ngược lại, ở nhóm hội nghị vừa (37,50% so với 25,00% đến 27,50%) và vùng khác cụm ngành (0,4840 MRR), tiêu đề và tóm tắt nguyên bản giữ ưu thế nhờ bảo toàn ngữ cảnh diễn ngôn toàn câu.

---

## 7. Thảo luận và Hạn chế (phần nhánh hội nghị)

### Ranh giới vận hành và hàm ý thiết kế hệ thống

Đặt kết quả nhánh hội nghị cạnh Thí nghiệm A và Thí nghiệm B cho thấy hai ranh giới vận hành cốt lõi. Thứ nhất, về truyền dẫn chất lượng trích xuất, dù Gemma2 9B dẫn đầu Thí nghiệm A (68,18% Micro F1; 70,39% Macro F1), độ phủ khía cạnh thấp ở các nguồn trích xuất thô (tỷ lệ bù điểm toàn văn 30,14% đến 33,56%, gấp đôi mức 15,00% của tập đã kiểm duyệt) khiến hiệu năng hạ nguồn bị chi phối bởi cơ chế bù điểm toàn văn khi đặt trọng số nặng vào dữ liệu. Thứ hai, về bổ trợ vai trò giữa các bài toán, trong khi Thí nghiệm B ưu tiên khía cạnh vấn đề (0,30) để khớp bài báo đồng chủ đề hẹp, nhánh hội nghị lại phát huy sức mạnh tại nhóm hội nghị lớn (vượt 5,04 điểm phần trăm trên SPECTER2) và vùng nhập nhằng cùng cụm ngành (vượt 3,53 điểm phần trăm Hit@3 trên Sentence BERT) nhờ sự đồng nhất cao về nhiệm vụ và tập dữ liệu của từng cộng đồng hội nghị, đồng thời cung cấp cơ sở giải thích minh bạch theo từng khía cạnh cho người dùng.

### Hạn chế

Nhánh hội nghị tồn tại ba hạn chế chính cần ghi nhận. Thứ nhất, nhãn đánh giá trong tập kiểm thử chỉ ghi nhận duy nhất một hội nghị nơi bài báo đã công bố, trong khi một bản thảo có thể phù hợp với nhiều hội nghị tương đương cùng phân ngành, khiến Hit@1 phản ánh một cận dưới bảo thủ. Thứ hai, phân bố cỡ mẫu theo quy mô hội nghị mất cân bằng cao khi nhóm nhỏ chỉ gồm 6 hội nghị với 9 bài kiểm thử trên nền 22 bài lịch sử, làm các chỉ số trên nhóm nhỏ nhạy cảm trước từng ca đơn lẻ. Thứ ba, do đầu vào chỉ giới hạn ở tiêu đề và tóm tắt, tỷ lệ bù điểm toàn văn ở các bộ trích xuất thô còn cao (30% đến 34%), và giao thức hiện tại mới chỉ vận hành theo phương thức gộp điểm từng bài trước mà chưa tích hợp phương thức gộp điểm từng khía cạnh trước.
