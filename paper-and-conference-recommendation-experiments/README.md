# DS300 — Đánh giá LLM trích xuất facet cho khuyến nghị bài báo và hội nghị

[Báo cáo bổ sung 202 cấu hình](docs/BO_SUNG_THUC_NGHIEM.md) · [Kết quả Exp B](data/exp_b/multifacet_v1/results/extra_v1/summary.csv) · [Kết quả hội nghị](results/conference_multifacet_v1/extra_v1/summary.csv)

Dự án nghiên cứu ảnh hưởng của **LLM trích xuất năm facet khoa học có dẫn chứng** tới chất lượng **tìm bài báo liên quan** và **khuyến nghị hội nghị từ nội dung manuscript**. Đầu vào chính là title và abstract; năm facet gồm `problem`, `task`, `method`, `dataset`, `contribution`.

[Hướng dẫn chạy](docs/RUN_EXPERIMENTS.md) · [Chỉ mục dữ liệu](data/README.md) · [Tài liệu](docs/README.md) · [Demo](../demo/README.md)

Bản tổng hợp bốn câu hỏi nghiên cứu nằm ở `../paper/Bao_cao_tong_hop_DS300.md` trên máy biên soạn. Các liên kết dưới đây dẫn đến kết quả trong Git.

## Bài toán và mục tiêu

Một extractor có điểm trích xuất cao chưa tự chứng minh rằng đầu ra của nó giúp xếp hạng bài báo hoặc hội nghị tốt hơn. Dự án so sánh các extractor dưới cùng điều kiện downstream để xác định chất lượng extraction, loại lỗi và chi phí liên hệ thế nào với hiệu quả khuyến nghị.

Mỗi facet mô tả một vai trò trong nội dung bài:

| Facet | Nội dung |
|---|---|
| Problem | Vấn đề nghiên cứu được giải quyết |
| Task | Nhiệm vụ cụ thể của bài |
| Method | Phương pháp được sử dụng hoặc đề xuất |
| Dataset | Dữ liệu, bộ dữ liệu hoặc tài nguyên được sử dụng |
| Contribution | Đóng góp được bài báo trình bày |

Concept đi kèm evidence từ văn bản nguồn. Facet thiếu bằng chứng được phép để rỗng. Phạm vi phương pháp chính là title/abstract; xử lý full text và giao diện upload PDF chưa phải yêu cầu của thực nghiệm offline.

Hai đầu ra downstream hướng tới:

- **Paper ranking:** từ một bài mốc hoặc manuscript, xếp hạng các bài liên quan.
- **Conference ranking:** từ manuscript, xếp hạng hội nghị theo mức phù hợp nội dung với hồ sơ các bài lịch sử của hội nghị.

## Bốn câu hỏi nghiên cứu

| Câu hỏi | Kết quả chính |
|---|---|
| RQ1 · Các LLM trích xuất đúng và đủ đến đâu? | [Exp A](data/exp_a/final/README.md) cho thấy Gemma2-9B đạt Micro-F1 cao nhất 68,18%, tiếp theo là Qwen3-8B với 66,73%. |
| RQ2 · Khi nào facet giúp xếp hạng? | [Exp B](data/exp_b/multifacet_v1/results/Bao_cao_tong_hop_Exp_B.md) với Sentence-BERT đạt nDCG@10 tổng thể 0,6975 khi chỉ dùng Full. Với truy vấn theo facet, kết hợp tăng từ 0,5283 lên 0,5501. |
| RQ3 · Đổi LLM khi cố định cách xếp hạng ảnh hưởng bao nhiêu? | Chênh lệch giữa năm LLM với Sentence-BERT là 0,0023 cho BO4 và 0,0064 cho BF4. [Hội nghị](results/conference_multifacet_v1/run_001/README.md) với SPECTER2 BO4 đạt Hit@3 từ 52,38% đến 54,17%. |
| RQ4 · F1, loại lỗi và thời gian chạy liên hệ thế nào với thứ hạng? | Gemma9B dẫn đầu F1, Qwen8B dẫn đầu BO4 với Sentence-BERT, Qwen14B dẫn đầu MRR hội nghị BO4. Qwen4B có thời gian Exp A ngắn nhất (3,29 giờ). Chỉ có năm mô hình nên các tương quan mang tính thăm dò. |

## Thiết kế thí nghiệm

**A · Trích xuất.** Gold400 có nhãn AI hỗ trợ đã rà soát, chia 280/60/60. Năm LLM dùng QLoRA và V-recall. Chọn checkpoint theo Micro-F1 trên Valid, ưu tiên Recall rồi epoch sớm hơn nếu hòa. Ghép ý một–một bằng chuẩn hóa và Qwen3-Embedding-0.6B với ngưỡng 0,85. Evidence dùng kiểm tra nguồn, chưa có điểm riêng. Gold400 ưu tiên bài giàu thông tin và từng được dùng khi phát triển quy trình.

**Stage 1 · So sánh biểu diễn.** Giữ cố định [Validated Silver](data/shared_facets/README.md) trên 4.210 bài. Full là tiêu đề và tóm tắt. BO1 dùng Full, BO2 lấy trung bình năm facet, BO3 dùng trọng số tối ưu và BO4 kết hợp Full với facet có trọng số. Nếu một phía thiếu facet, thay điểm facet đó bằng điểm Full. Ba encoder gồm TF-IDF, Sentence-BERT và SPECTER2.

- [Bài báo](data/exp_b/multifacet_v1/README.md) dùng 15 bài mốc Dev và 35 Test. BF1 dùng Full, BF3 dùng facet đích, BF4 kết hợp cả hai. Chọn trọng số trên Dev. Test dùng nDCG@10 trên 35 truy vấn Overall và trung bình đều năm facet trên 166 truy vấn theo khía cạnh.
- [Hội nghị](docs/CONFERENCE_GUIDE.md) dùng 5-fold CV trên 602 bài lịch sử đến 2015, đánh giá 168 bài giai đoạn 2016–2019 trên 30 hội nghị. So sánh bốn phép gộp theo Hit@1/3/5, MRR và Macro Hit@3. Nơi công bố là nhãn quan sát được, không phản ánh xác suất nhận bài.

**Stage 2 · Thay extractor.** Khóa cấu hình từng tác vụ rồi thay đồng thời cả hai phía bằng đầu ra của từng LLM. Trọng số dùng chung giữa các LLM trong một phép so sánh. Bảng 6.3 kiểm tra riêng việc chuyển trọng số BO3 từ B sang hội nghị.

## LEGACY

[Đề cương tháng 10](docs/PAPER_STRUCTURE_SHARED_FACET_WEIGHTS_2026-10-23.md), baseline B dùng nhãn mock, C/D/E và conference_recommendation_v2 ghi lại các hướng cũ. Xem [chỉ mục tài liệu](docs/README.md) để phân biệt các phiên bản.
