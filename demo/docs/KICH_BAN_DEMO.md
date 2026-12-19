# KỊCH BẢN DEMO HỆ THỐNG DS300 FACETREC
**Hệ thống Trích xuất 5-Facet & Khuyến nghị Bài báo Khoa học + Hội nghị (Paper & Conference Recommendation)**

> **Thời lượng dự kiến:** 8–10 phút  
> **Mục tiêu:** Trình diễn trọn vẹn giá trị của tín hiệu **5-Facet** (`Problem`, `Task`, `Method`, `Dataset`, `Contribution`) từ lúc tìm kiếm bài báo, tự động nhận diện ý định khía cạnh bằng LLM, đến khuyến nghị **Bài báo liên quan (BO / BF4)**, khuyến nghị **Hội nghị khoa học (30 venues)**, giải thích minh bạch và so sánh đa LLM Extractor.

---

## 0. Chuẩn bị trước khi trình bày (Checklist 2 phút)

1. **Cấu hình `demo/.env`:**
   - Giữ `INTENT_LLM_PROVIDERS=gemini,bedrock_claude,bedrock_deepseek` (ưu tiên gọi **Gemini free** đầu tiên, chỉ dùng AWS Bedrock làm dự phòng nếu Gemini hết quota).
   - Đảm bảo `GEMINI_API_KEY` đã điền (có thể điền nhiều key cách nhau bằng dấu phẩy).
2. **Khởi động hệ thống:**
   - Backend FastAPI chạy tại `http://localhost:8000` (kiểm tra `/api/v1/health` trả `ok`).
   - Frontend chạy tại `http://localhost:5173` (hoặc truy cập trực tiếp qua backend đã build `dist/`).
3. **Chuẩn bị sẵn 1 tab sạch** ở trang chủ `/` (`ExplorePage`), mở sẵn `Hồ sơ đọc` (`ProfileDrawer`) kiểm tra trạng thái sạch (hoặc đã có 1–2 bài mẫu nếu muốn cho thấy Feed cá nhân hóa ngay).
4. **Nếu trình diễn Live LLM Extractor (tùy chọn khi có GPU):** mở góc phải trên nút **Hệ thống (`SystemDrawer`)**, nạp sẵn `Qwen3-4B` trước khi thuyết trình để tránh chờ tải model.

---

## Phần 1: Trang chủ Khám phá & Gợi ý Tổng thể (Overall) — *1 phút*

**Màn hình:** Trang chủ `/` ([ExplorePage](file:///e:/08_Project/Paper-and-conference-recommendation/demo/frontend/src/pages/ExplorePage.tsx))

### Thao tác
1. Giới thiệu bố cục trang chủ gồm 2 khu vực chính:
   - **Thanh tìm kiếm học thuật** (hỗ trợ 3 phạm vi: *Tất cả Kho + OpenAlex*, *Chỉ kho 4.210 bài*, *Chỉ bài mới OpenAlex*).
   - **Feed "Gợi ý dành riêng cho bạn"** bên dưới.
2. **Mở menu lựa chọn trên Feed trang chủ:**
   - Bấm mở dropdown **`Mô hình Embedding`** để show đủ **4 encoder** (`TF-IDF`, `Sentence-BERT all-mpnet-base-v2`, `SPECTER2`, `BERT-base-uncased`) → chọn **`Sentence-BERT all-mpnet-base-v2 (768d - Chuẩn Exp B)`**.
   - Bấm mở dropdown **`Khuyến nghị Bài báo`** để show 3 chế độ tổng thể (`Whole-Text`, `Equal 5-Facet`, `Weighted 5-Facet`).
   - Mở thử **`Hồ sơ đọc`** ở góc trên phải để cho thấy hồ sơ 5-Facet tích lũy (rồi đóng lại).
3. Click mở **1 bài báo bất kỳ từ Feed trang chủ** → cho thấy mặc định hệ thống mở ở chế độ **Tổng thể (`Overall`)**.

### Lời dẫn / Điểm nhấn thuyết trình
> *"Khi người dùng mới vào trang chủ và chưa có ý định tìm theo một khía cạnh cụ thể nào, hệ thống sử dụng chế độ **Gợi ý Tổng thể (Overall)** — khớp với phát hiện của thực nghiệm Exp-B mới nhất rằng ở nhu cầu tổng quan, so khớp toàn văn (BO1) kết hợp hồ sơ đọc tổng thể cho độ ổn định cao nhất."*

---

## Phần 2: Tìm kiếm có nhận diện ý định khía cạnh (LLM Intent Router) + Gợi ý Bài báo theo Facet (BF4) — *3 phút*

**Màn hình:** `/` → click bài từ Search → `/analyses/:id` ([AnalysisResultPage](file:///e:/08_Project/Paper-and-conference-recommendation/demo/frontend/src/pages/AnalysisResultPage.tsx))

### Thao tác 2A — Truy vấn thiên về `Method` (Phương pháp)
1. Quay lại trang chủ `/`, chọn phạm vi **Chỉ kho có sẵn (4.210 bài)** (để mở bài tức thì, không phải đợi trích xuất OpenAlex).
2. Gõ vào ô tìm kiếm:
   - **`contrastive learning for graph neural networks`**
3. **Show thanh LLM Intent Router trong dropdown kết quả tìm kiếm:**
   - Lúc mới gõ (chưa bấm `Tìm kiếm`), chỉ rõ hệ thống **không tự gọi LLM** (tránh tốn quota/rate limit khi gõ chậm) và hiện dòng nhắc có thể nhấn `Enter`, bấm `Phân tích bằng AI` hoặc chọn thủ công 6 nút bên dưới.
   - **Bấm mở dropdown chọn Model AI** để show đủ các model cấu hình sẵn từ `.env`: `Tự động (gemini → bedrock_claude → bedrock_deepseek)`, **4 model Gemini free** (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`), `Claude Haiku 4.5 (AWS Bedrock)`, `DeepSeek (AWS Bedrock)` và `Tắt AI`.
   - Bấm nút **`Tìm kiếm`** → Gemini phản hồi nhanh và tự động gắn nhãn **`Hướng gợi ý khi mở bài: Phương pháp (Method) (gemini)`**.
4. Click vào bài đầu tiên trong danh sách kết quả search.
5. Trang kết quả phân tích hiện ra 3 tầng rõ ràng:
   - **Tầng 1 (Abstract nguồn):** bấm vào một câu dẫn chứng ở 5 ô facet → **Abstract tự động highlight đúng câu gốc** (chứng minh hệ thống không bịa thông tin, có bằng chứng đối chiếu).
   - **Tầng 2 (5 Facets):** `Problem`, `Task`, `Method`, `Dataset`, `Contribution`.
   - **Tầng 3 — Cột trái (`Gợi ý Bài báo liên quan`):**
     - Chỉ vào thanh **6 nút ưu tiên khía cạnh (BF4)** ngay trên danh sách: nút **`Method`** đang được tự động bật kèm nhãn *`Từ tìm kiếm "contrastive learning..."`*.
     - Chỉ vào dòng chú thích công thức đang chạy: **`BF4 theo khía cạnh Method: 0.8 × Toàn văn + 0.2 × Method (fallback sang Toàn văn nếu thiếu facet)`**.

### Thao tác 2B — Chuyển nút Facet tức thì (So sánh trực quan BF4 vs Tổng thể)
1. Ngay trên cột **Gợi ý Bài báo liên quan**, bấm chuyển nút từ **`Method`** → **`Dataset`** → **`Problem`** → **`Tổng thể`**.
2. Cho hội đồng quan sát **Top bài báo liên quan thay đổi ngay lập tức** (rerank dưới vài chục ms, không cần gọi lại LLM):
   - Chọn **`Method`**: ưu tiên bài có chung kỹ thuật/mô hình.
   - Chọn **`Dataset`**: đẩy lên các bài dùng chung bộ dữ liệu/benchmark.
   - Chọn **`Tổng thể`**: quay về xếp hạng toàn cục (BO1/BO4).
3. Click vào tiêu đề **1 bài báo trong Top 3 gợi ý** → mở trang **Giải thích bài báo** (`/analyses/:id/papers/:paperId` – [PaperDetailPage](file:///e:/08_Project/Paper-and-conference-recommendation/demo/frontend/src/pages/PaperDetailPage.tsx)):
   - Cho thấy bảng đối chiếu từng khía cạnh giữa **bài gốc** và **bài được gợi ý** kèm điểm cosine thành phần.

### Thao tác 2C — Kiểm chứng câu search khác (tùy chọn nếu còn thời gian)
- Thử gõ **`SciFact benchmark dataset`** → LLM tự bắt **`Dataset`**.
- Thử gõ **`Attention Is All You Need`** (tên bài báo cụ thể, không thiên về facet nào) → LLM tự trả về **`Tổng thể (Overall)`** (không ép chọn bừa facet).

### Lời dẫn / Điểm nhấn thuyết trình
> *"Trong thực nghiệm Exp-B Multifacet v1, chúng em chứng minh tín hiệu facet phát huy giá trị mạnh nhất khi người đọc có mục đích cụ thể theo một khía cạnh $t$: công thức **BF4** ($\beta G + (1-\beta)F_t$) vượt trội so khớp toàn văn (BF1) trên cả 5 khía cạnh (có ý nghĩa thống kê với 95% CI > 0). Ở ứng dụng thực tế, thay vì bắt người dùng cấu hình phức tạp, LLM Router đọc ngay câu tìm kiếm để tự chọn khía cạnh $t$ mặc định, đồng thời vẫn cho phép người dùng bấm chuyển 6 nút để kiểm soát hoàn toàn."*

---

## Phần 3: Khuyến nghị Hội nghị Khoa học (Conference Recommendation) — *2.5 phút*

**Màn hình:** Cột phải trên `/analyses/:id` → click vào 1 hội nghị → `/analyses/:id/conferences/:conferenceId` ([ConferenceDetailPage](file:///e:/08_Project/Paper-and-conference-recommendation/demo/frontend/src/pages/ConferenceDetailPage.tsx))

### Thao tác
1. Quay lại trang kết quả phân tích `/analyses/:id` vừa mở, tập trung vào **Cột phải (`Gợi ý Hội nghị phù hợp`)**.
2. Giải thích ngắn bối cảnh dữ liệu:
   - Xếp hạng **30 hội nghị khoa học** dựa trên **602 bài báo lịch sử** (tập Train $\le 2015$, kiểm định theo thời gian trên 168 bài Test giai đoạn 2016–2019, tách biệt hoàn toàn để tránh rò rỉ dữ liệu).
3. **Bấm mở dropdown phương pháp gợi ý hội nghị** để show đủ **6 phương pháp chuẩn báo cáo mới**:
   - `Full-text Temp-Softmax` *(BERT: k=30, $\tau=0.02$; SPECTER2: k=25, $\tau=0.05$)*
   - `Full-text Prior-Norm (Tail)` *(k=30, $\tau=0.20, \alpha=0.5$ — cứu nhóm hội nghị Tail)*
   - `Paper-First Sum-kNN (k=25)` *(Locked $w^*_{\text{Exp B}}$ + Dynamic Renormalization)*
   - `Facet-First Top-m (Locked Exp B)` *(m=2 SPECTER2 / m=3 BERT)*
   - `Facet-First Top-m (Venue-Aligned 0.2×5)` *(thắng Full-text +6,79% ở vùng Intra-Discipline)*
   - `Adaptive Fusion (β=0.3)` *(tham chiếu lai)*
4. Đổi thử `Embedding` ở góc trên (`TF-IDF` → `BERT-base` / `SPECTER2`) để thấy thứ hạng Top hội nghị cập nhật trực tiếp.
5. **Click vào Hội nghị Top 1** (ví dụ: *ACL / EMNLP / NeurIPS / AAAI...*) để mở trang **Chi tiết & Giải thích Hội nghị** (`ConferenceDetailPage`):
   - **Hồ sơ chủ đề hội nghị:** số lượng bài lịch sử, khoảng năm công bố, đặc trưng lĩnh vực.
   - **Biểu đồ/Bảng điểm khớp theo 5 Facet:** cho thấy hội nghị này khớp mạnh với bài báo của người dùng ở khía cạnh nào (vd: mạnh về `Problem`, `Task`, `Method`).
   - **Top bài báo lịch sử đại diện:** liệt kê các bài báo đã từng được chấp nhận tại hội nghị đó có độ tương đồng facet cao nhất với bài hiện tại (kèm bằng chứng), giúp tác giả tự kiểm chứng trước khi quyết định nộp bài.

### Lời dẫn / Điểm nhấn thuyết trình
> *"Khác với các hệ thống gợi ý hội nghị kiểu hộp đen chỉ trả ra một danh sách tên hội nghị, hệ thống giải thích rõ vì sao bài báo phù hợp với hội nghị đó dựa trên 5 khía cạnh khoa học và dẫn chứng trực tiếp bằng các bài báo lịch sử từng được đăng tại hội nghị đó."*

---

## Phần 4: Phân tích bài báo mới (Input mới / OpenAlex) & Cá nhân hóa Hồ sơ đọc — *1.5 phút*

**Màn hình:** `/analyze` ([InputPage](file:///e:/08_Project/Paper-and-conference-recommendation/demo/frontend/src/pages/InputPage.tsx)) & `Hồ sơ đọc` (`ProfileDrawer`)

### Thao tác
1. Chuyển sang tab **Phân tích bản thảo (`/analyze`)**:
   - **Cách nhanh (an toàn khi demo):** chọn 1 trong **168 bài mẫu Test** ở chế độ *Mẫu có sẵn (Precomputed)* → hiện kết quả 5-Facet + Bài báo + Hội nghị tức thì.
   - **Cách Live (khi có GPU đã nạp `Qwen3-4B`):** dán Title + Abstract của một bài báo mới (hoặc tìm bài mới 2025–2026 từ **OpenAlex** ở trang chủ rồi bấm *Phân tích bài báo*) → hệ thống chạy QLoRA LLM trích xuất 5-Facet trực tiếp, tự động đối chiếu bằng chứng trong Abstract và xếp hạng Bài báo + Hội nghị.
2. Mở nút **Hồ sơ đọc (`ProfileDrawer`)** ở góc trên phải:
   - Cho thấy các bài vừa xem/phân tích đã tự động được tổng hợp thành **hồ sơ 5-Facet cá nhân** (độ phủ từng facet + các khái niệm nổi bật).
   - Quay về trang chủ `/` → Feed **"Gợi ý dành riêng cho bạn"** đã tự động cập nhật theo lịch sử đọc mới nhất.

---

## Phần 5: So sánh đa LLM Extractor (Exp-A → Exp-B & Conference) — *1 phút*

**Màn hình:** `/compare` ([ComparePage](file:///e:/08_Project/Paper-and-conference-recommendation/demo/frontend/src/pages/ComparePage.tsx)) *(hoặc bấm nút **So sánh extractor** ngay từ trang kết quả phân tích)*

### Thao tác
1. Chọn cùng một bài báo, so sánh song song 2–3 mô hình trích xuất 5-Facet (ví dụ: **`Qwen3-4B`** vs **`Qwen3-8B`** / **`Qwen3-14B`** / **`Llama-3.1-8B`** / **`Gemma-2-9B`**).
2. Chỉ ra sự khác biệt về độ chi tiết của các khía cạnh trích xuất (`Problem`, `Task`, `Method`, `Dataset`, `Contribution`) và sự thay đổi tương ứng ở danh sách gợi ý bài báo / hội nghị.

### Lời dẫn / Điểm nhấn thuyết trình
> *"Trang so sánh này trực quan hóa câu hỏi nghiên cứu cốt lõi của đề tài: chất lượng trích xuất 5-Facet từ các LLM mã nguồn mở khác nhau (4B–14B) ảnh hưởng trực tiếp như thế nào đến bài toán hạ nguồn là khuyến nghị bài báo và khuyến nghị hội nghị."*

---

## Bộ truy vấn mẫu gợi ý khi trình diễn (dễ ăn điểm)

| Truy vấn gõ vào ô Search | Khía cạnh LLM tự nhận diện | Ghi chú trình diễn |
|---|---|---|
| `contrastive learning for graph neural networks` | **`Method`** | Rõ nhất để demo BF4 theo phương pháp |
| `SciFact benchmark dataset for claim verification` | **`Dataset`** | Chứng minh khả năng bắt nhu cầu tìm bộ dữ liệu |
| `hallucination in large language models` | **`Problem`** | Thiên về vấn đề nghiên cứu |
| `named entity recognition in biomedical text` | **`Task`** | Thiên về nhiệm vụ hạ nguồn |
| `Attention Is All You Need` | **`Overall`** | Chứng minh LLM không chọn bừa facet khi gõ tên bài báo |

---

## Phương án dự phòng (Backup Plan) khi đang demo

1. **Mất mạng hoặc hết quota Gemini free:**
   - Hệ thống tự động chuyển sang dự phòng trong `INTENT_LLM_PROVIDERS` (hoặc fallback an toàn về `Tổng thể` sau 5 giây, không bao giờ lỗi trắng trang).
   - Vẫn có thể bấm trực tiếp **6 nút chọn facet** ngay trên dropdown search hoặc trên trang kết quả phân tích để trình diễn BF4 bình thường.
2. **Không có GPU / GPU chậm khi Live Extract:**
   - Ưu tiên chọn phạm vi **Chỉ kho có sẵn (4.210 bài)** ở trang chủ hoặc dùng chế độ **Mẫu có sẵn (168 bài Test)** trong `/analyze` — toàn bộ 5-Facet, BF4, Conference Recommendation và Compare đều chạy tức thì (~vài chục ms).
3. **OpenAlex API chậm:**
   - Chuyển công tắc phạm vi tìm kiếm từ *Tất cả* sang **Chỉ kho có sẵn (4.210 bài)** để tìm kiếm cục bộ tức thì.
