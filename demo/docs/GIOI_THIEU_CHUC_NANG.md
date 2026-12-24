# Giới thiệu Các Chức năng Hệ thống — DS300 FacetRec

Tài liệu tổng hợp toàn bộ các chức năng chính của ứng dụng web **DS300 FacetRec** (*Hệ thống Trích xuất 5-Facet Khoa học & Khuyến nghị Bài báo + Hội nghị*) trên nhánh `feat/demo_v3`.

---

## 1. Tra cứu Bài báo & Feed Gợi ý Cá nhân hóa (`ExplorePage` — `/`)

Trang chủ tích hợp tìm kiếm học thuật đa nguồn và bảng tin gợi ý bài báo cá nhân hóa theo hồ sơ đọc của người dùng.

### Tìm kiếm đa nguồn
- Hỗ trợ 3 phạm vi tìm kiếm chuyển đổi trực tiếp:
  - **Tất cả (Kho + OpenAlex):** kết hợp kho bài báo chuẩn hóa cục bộ và bài báo mới nhất từ bên ngoài.
  - **Chỉ kho có sẵn (4,210 bài):** truy xuất tức thì trên tập bài báo đã có sẵn 5-Facet và vector 6 trường.
  - **Chỉ bài mới (OpenAlex):** tìm bài báo khoa học mới nhất qua OpenAlex API *(tự động fallback sang arXiv API khi bị giới hạn truy cập)*.

### AI Search Intent Router (Nhận diện ý định khía cạnh)
- Phân tích câu truy vấn tự nhiên của người dùng để xác định khía cạnh mục tiêu trong 6 lựa chọn: **Tổng thể (`overall`)**, **Vấn đề (`problem`)**, **Nhiệm vụ (`task`)**, **Phương pháp (`method`)**, **Bộ dữ liệu (`dataset`)**, **Đóng góp (`contribution`)**.
- Chỉ gọi AI khi người dùng chủ động nhấn `Enter` hoặc bấm **Phân tích bằng AI** (không tự gọi khi đang gõ); luôn cho phép chọn thủ công 1 trong 6 nút khía cạnh để ghi đè.
- Hỗ trợ chọn model hoặc chế độ tự động dự phòng qua nhiều provider (`Gemini`, `AWS Bedrock Claude Haiku 4.5 / DeepSeek`, `Tắt AI`).

### Feed "Gợi ý dành riêng cho bạn"
- **Chế độ Cold-Start (khi người dùng chưa có bài báo nào trong hồ sơ):** tự động áp dụng chiến lược sắp xếp khởi đầu có thể giải thích gồm 3 tiêu chí (tính sẵn lúc khởi động, độ trễ 0ms):
  1. **Độ đầy đủ khía cạnh (Facet Completeness):** ưu tiên các bài có đủ `5/5` facet để ngay khi người dùng chọn bài đầu tiên, cả 5 chiều vector hồ sơ đều được kích hoạt.
  2. **Đa dạng hội nghị & chủ đề (Venue Diversity — Round-Robin):** xếp xen kẽ các bài từ nhiều hội nghị khoa học thực tế khác nhau (NLP, CV, ML, IR, Data Mining, HCI, Speech...) để tối đa hóa khả năng khám phá sở thích ngay trên trang đầu.
  3. **Tính mới (Recency):** ưu tiên các bài xuất bản gần hơn trong từng hội nghị và nhóm còn lại của kho 4,210 bài.
- **Chế độ Cá nhân hóa (khi đã có ≥ 1 bài trong hồ sơ):** tự động tổng hợp vector trung bình 5-Facet từ các bài báo trong **Hồ sơ & Lịch sử** của người dùng để xếp hạng gợi ý trên kho 4,210 bài.
- Cho phép đổi nóng trực tiếp:
  - **3 bộ Embedding:** `Sentence-BERT (all-mpnet-base-v2)`, `SPECTER2 (allenai/specter2_base)`, `TF-IDF`.
  - **4 phương pháp Tổng thể:** `BO1 · Toàn văn`, `BO2 · 5-Facet Trọng số đều`, `BO3 · 5-Facet Có trọng số`, `BO4 · Lai Toàn văn + 5-Facet`.

---

## 2. Xem trước & Trích xuất 5-Facet Có Dẫn chứng (`ExplorePaperDetailPage` → `AnalysisResultPage`)

- Hiển thị thông tin bài báo (tiêu đề, tác giả, năm, hội nghị, số trích dẫn, liên kết gốc và toàn văn Abstract) cùng cấu hình Encoder / Phương pháp gợi ý trước khi phân tích.
- Phân tách nội dung bài báo thành **5 khía cạnh khoa học cốt lõi**:
  - **Problem** (Vấn đề nghiên cứu)
  - **Task** (Nhiệm vụ cụ thể)
  - **Method** (Phương pháp / mô hình)
  - **Dataset** (Dữ liệu / benchmark)
  - **Contribution** (Đóng góp chính)
- **Dẫn chứng nguồn nguyên văn (Grounded Evidence):** Bấm vào câu trích dẫn ở bất kỳ ô facet nào, hệ thống tự động tô sáng đúng câu gốc tương ứng trong Abstract.
- Hỗ trợ cả **bài trong kho** (hiển thị tức thì) và **bài mới từ OpenAlex** (chạy **Live QLoRA LLM** trực tiếp trên GPU để trích xuất 5-Facet).

---

## 3. Khuyến nghị Bài báo Liên quan & Giải thích Đối chiếu (`AnalysisResultPage` → `PaperDetailPage`)

- Xếp hạng Top-k (`5 / 10 / 20`) bài báo liên quan nhất trong kho 4,210 bài theo 2 chế độ:
  - **Chế độ Tổng thể (`BO1–BO4`):** áp dụng khi người dùng phân tích tổng quát (`target_facet = overall`).
  - **Chế độ Ưu tiên khía cạnh (`BF4`):** tự động kích hoạt khi bài báo được mở từ câu tìm kiếm có nhận diện facet mục tiêu, hoặc khi người dùng bấm chọn trực tiếp 1 trong 5 nút facet trên thanh **Ưu tiên khía cạnh (BF4)**. Khi BF4 đang bật, dropdown `BO1–BO4` tự khóa và hệ thống hiển thị rõ công thức lai toàn văn + khía cạnh mục tiêu đang áp dụng.
- Mỗi bài báo gợi ý hiển thị điểm tương đồng và **Top-3 khía cạnh trùng khớp mạnh nhất**.
- **Trang Chi tiết & Giải thích Bài báo (`PaperDetailPage`):** đối chiếu trực quan từng khía cạnh giữa bài truy vấn và bài được gợi ý kèm điểm cosine thành phần.

---

## 4. Khuyến nghị Hội nghị Khoa học & Giải thích Minh bạch (`AnalysisResultPage` → `ConferenceDetailPage`)

- Xếp hạng **30 hội nghị khoa học** dựa trên hồ sơ **602 bài báo lịch sử** (tách biệt theo thời gian, không rò rỉ dữ liệu).
- Hỗ trợ đổi nóng **7 phương pháp gợi ý hội nghị** trên cả 3 bộ Embedding (`Sentence-BERT`, `SPECTER2`, `TF-IDF`):
  - `Full-text Temp-Softmax`
  - `Full-text Prior-Norm` *(cân bằng mật độ cho các hội nghị ít bài)*
  - `Paper-First Equal-weight (0.20 × 5)`
  - `Paper-First Sum-kNN (Có trọng số)`
  - `Facet-First Top-m (Có trọng số)`
  - `Facet-First Top-m (Venue-Aligned)`
  - `Coverage-Aware Adaptive Fusion`
- **Trang Chi tiết & Giải thích Hội nghị (`ConferenceDetailPage`):**
  - Hiển thị hồ sơ chủ đề hội nghị (số bài lịch sử, khoảng năm công bố, liên kết chính thống).
  - Bảng điểm phù hợp theo từng facet giữa bài truy vấn và hội nghị.
  - Danh sách **các bài báo lịch sử đại diện** từng xuất bản tại hội nghị đó có độ tương đồng cao nhất để người dùng tự kiểm chứng.

---

## 5. Phân tích Manuscript (`InputPage` — `/analyze`)

- Cho phép nhập trực tiếp **Title** và **Abstract** của một bản thảo nghiên cứu mới để trích xuất 5-Facet, gợi ý bài báo liên quan và gợi ý hội nghị phù hợp.
- Hỗ trợ 2 chế độ chạy:
  - **Mẫu có sẵn (Precomputed):** chọn và tìm lọc nhanh trong **168 bài Test sạch (2016–2019)** đã có sẵn đầu ra thật của cả 5 mô hình LLM.
  - **Trực tiếp (Live):** chạy trích xuất 5-Facet trực tiếp bằng QLoRA LLM đang nạp trên GPU (hoặc fallback heuristic khi không dùng GPU).
- Cho phép chọn sẵn Extractor, Embedding, Phương pháp gợi ý Bài báo và Phương pháp gợi ý Hội nghị trước khi chạy.

---

## 6. So sánh Đa LLM Extractor (`ComparePage` — `/compare`)

- Đối chiếu song song đầu ra 5-Facet giữa **5 mô hình LLM mã nguồn mở**: `Qwen3-4B`, `Qwen3-8B`, `Qwen3-14B`, `Llama3.1-8B`, `Gemma2-9B`.
- Hỗ trợ 2 chế độ:
  - **Mẫu có sẵn:** so sánh tức thì trên 168 bài Test sạch.
  - **Chạy tuần tự trực tiếp (Live):** chạy lần lượt các mô hình đã nạp trên GPU cho cùng một bản thảo bất kỳ.
- Trực quan hóa sự khác biệt về độ chi tiết của 5 facet trích xuất và tác động tương ứng tới kết quả xếp hạng bài báo và hội nghị.

---

## 7. Hồ sơ & Lịch sử (`ProfileDrawer`) và Quản lý Hệ thống (`SystemDrawer`)

### Hồ sơ & Lịch sử (`ProfileDrawer`)
- Lưu bền vững lịch sử các bài báo đã đọc và phân tích trong cơ sở dữ liệu **SQLite** (các bài từ OpenAlex hoặc Manuscript mới được gắn cờ cô lập `is_external = 1` để xây dựng vector hồ sơ mà không làm nhiễu kho 4,210 bài ứng viên).
- **Theo dõi tiến trình phân tích ngầm:** khi người dùng rời khỏi trang trong lúc GPU đang trích xuất 5-Facet, nút **Hồ sơ** trên thanh điều hướng hiển thị trạng thái đang chạy và ngăn **Hồ sơ & Lịch sử** hiển thị thẻ tiến trình trực tiếp; khi hoàn tất sẽ tự động đồng bộ vào hồ sơ và cho phép bấm mở ngay trang kết quả.
- Hỗ trợ xem lại kết quả cũ, xóa từng bài hoặc làm mới toàn bộ hồ sơ đọc.

### Hệ thống & Model Runtime (`SystemDrawer`)
- Cấu hình địa chỉ Backend API và theo dõi trạng thái kết nối, model đang nạp và trạng thái worker (`Đang rảnh` / `Đang bận`).
- Tự động nhận diện dung lượng VRAM GPU để mở khóa các model phù hợp (Local 4GB VRAM mở `Qwen3-4B`; Kaggle T4 x2 30GB VRAM mở đủ 5/5 model).
- **Multi-GPU Resident Pool & LRU Eviction:** trên hệ thống 2 GPU, giữ thường trú nhiều model cùng lúc để chuyển đổi trong **0 giây**, tự động giải phóng model ít dùng nhất theo từng GPU khi nạp model mới và khóa độc lập từng GPU để tránh xung đột khi nạp hoặc suy luận.
