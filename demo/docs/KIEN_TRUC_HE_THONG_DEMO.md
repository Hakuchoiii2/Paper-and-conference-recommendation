# Kiến trúc Lưu trữ & Truy xuất Hệ thống Demo — DS300 FacetRec

> Tài liệu ghi lại ý đồ thiết kế tầng dữ liệu, cơ chế truy xuất đa khía cạnh, khả năng triển khai trên Kaggle GPU và các câu hỏi phản biện thường gặp khi bảo vệ đồ án/NCKH DS300.

---

## 1. Tổng quan Kiến trúc 3 Tầng (Tách bạch Lưu trữ & Truy xuất)

Hệ thống demo **DS300 FacetRec** không dồn toàn bộ dữ liệu vào một CSDL đơn lẻ, mà tách rõ thành **3 thành phần chuyên biệt** theo đúng chuẩn kiến trúc của các hệ thống Information Retrieval / Recommendation thực tế:

1. **Relational Profile & Cache Store (`SQLite` — `_local/demo_artifacts/user_profiles.db`)**
   - Là hệ quản trị CSDL quan hệ chuẩn (hỗ trợ SQL, khóa chính, giao dịch ACID, lưu bền vững trên đĩa qua nhiều lần khởi động lại server).
   - Quản lý 3 bảng nghiệp vụ động theo người dùng:
     - `profile_interactions`: lịch sử các bài báo mỗi `user_id` đã đọc/phân tích (kèm 5 facets trích xuất).
     - `cached_papers`: cache nội dung & kết quả trích xuất của các bài báo mới lấy từ bên ngoài (OpenAlex).
     - `external_paper_vectors`: lưu bền vững vector 6 trường (`whole_text` + 5 facets) cho từng bài **ngoài kho chuẩn hóa** theo từng encoder (`sbert-mpnet`, `specter2`) kèm cờ **`is_external = 1`** và `content_hash`.

2. **In-Memory Multi-Facet Vector Store (`.npz` Precomputed Matrices)**
   - Kho chuẩn hóa gồm **4.210 bài báo** và **30 hội nghị** (602 bài Train sạch) được mã hóa trước thành ma trận NumPy `float32` chuẩn hóa $L_2$ kích thước `(4210, 768)` cho 6 trường (`whole_text`, `problem`, `task`, `method`, `dataset`, `contribution`).
   - Hỗ trợ đồng bộ đúng **3 mô hình embedding** đã chốt giữa **Exp B (`multifacet_v1`)** và **Conference (`stage1`/`stage2`)**:
     - **Sentence-BERT (`all-mpnet-base-v2`, 768d)** — Mặc định & pre-warm nền khi khởi động server.
     - **SPECTER2 (`allenai/specter2_base`, 768d)** — Encoder chuyên biệt văn bản khoa học.
     - **TF-IDF Cosine** — Baseline từ vựng nhanh.
   - Tổng dung lượng ma trận trong RAM chỉ khoảng **~75 MB / encoder**, cho phép tính toán exact cosine và đổi nóng công thức (`BO1–BO4`, `BF4`) với độ trễ **~5–10 ms**.

3. **Hybrid Live Ingestion (OpenAlex API + QLoRA LLM)**
   - Cho phép tra cứu bài báo mới nhất (2025–2026) từ **OpenAlex API** bên cạnh kho 4.210 bài cục bộ.
   - Khi người dùng mở phân tích một bài mới ngoài kho, mô hình **QLoRA LLM** trích xuất trực tiếp 5 khía cạnh khoa học, mã hóa vector 6 trường một lần duy nhất theo batch, rồi lưu vào `external_paper_vectors` (`is_external = 1`) để tái sử dụng vĩnh viễn.

---

## 2. Quy tắc Cô lập Bài Ngoài Kho (`is_external = 1`)

- Các bài báo lấy từ OpenAlex hoặc bản thảo (Manuscript) do người dùng nhập vào được đánh dấu **`is_external = 1`** trong bảng `external_paper_vectors`.
- **Mục đích duy nhất:** đóng góp vào việc xây dựng **vector hồ sơ người dùng 5-Facet** (5-Facet Mean Vector) ngay lập tức và bền vững sau khi restart server (**~5–6 ms** đọc trực tiếp từ SQLite, không cần encode lại hay thậm chí chưa cần load PyTorch).
- **Chống rò rỉ tập ứng viên:** Hàm xếp hạng gợi ý (`_rank_against_kb_bert`) **chỉ chấm điểm và trả về ứng viên từ đúng 4.210 bài trong kho KB chuẩn hóa** — không bao giờ gợi ý ngược các bài `is_external = 1` ra ngoài.

---

## 3. So sánh Lựa chọn CSDL & Khả năng Chạy trên Kaggle

| Phương án CSDL | Chạy trên Kaggle GPU | Độ trễ truy xuất | Đánh giá |
|---|---|---|---|
| **PostgreSQL (+ pgvector) / MySQL / MongoDB / Milvus** | Bất tiện & dễ lỗi (Kaggle không hỗ trợ Docker daemon, không giữ service nền, reset đĩa mỗi phiên) | Chậm hơn do overhead mạng/query | Không phù hợp cho demo Kaggle |
| **Qdrant / ChromaDB (embedded local)** | Chạy được qua `pip install` | ~30–100 ms (cần query 6 trường + xử lý mask `PRESENT` & fallback `BO4`/`BF4`) | Phức tạp hơn nhưng không tăng độ chính xác ở quy mô 4.210 bài |
| **SQLite + In-Memory NumPy (Exact Matrix)** *(Đang dùng)* | **Cực mượt** (100% file-based, không cần server nền, đóng gói thẳng vào Kaggle Dataset) | **5–10 ms** | **Tối ưu nhất** cho cả Local lẫn Kaggle |

> **Lộ trình mở rộng (Scalability):** Khi kho bài báo tăng từ 4.210 bài lên quy mô **> 100.000 – hàng triệu bài**, có thể giữ nguyên toàn bộ logic xếp hạng đa khía cạnh và chỉ cần thay lớp In-Memory NumPy bằng **FAISS (`IndexFlatIP` / `IndexHNSWFlat`)** hoặc **Qdrant**, kết hợp **SQLite FTS5 / Elasticsearch** cho tìm kiếm từ khóa.

---

## 4. Câu trả lời Chuẩn bị cho Phản biện Hội đồng (Q&A)

**Câu hỏi:** *"Tại sao hệ thống không dùng PostgreSQL, MongoDB hay Vector DB như Qdrant/Milvus để lưu và truy xuất?"*

**Trả lời gợi ý:**
> *"Với quy mô kho nghiên cứu 4.210 bài (~75 MB vector 6 trường), kiến trúc **In-Memory Exact Vector Matrix kết hợp SQLite** cho phép truy xuất chính xác 100% (exact cosine, không có sai số xấp xỉ ANN) chỉ trong **~5–8 ms**, đồng bộ tuyệt đối với kết quả thực nghiệm Exp B & Conference và dễ dàng đóng gói chạy độc lập trên Kaggle GPU không cần server nền. Hệ thống đã tách rõ tầng hồ sơ người dùng (`SQLite` quản lý lịch sử tương tác và vector bài ngoài kho gắn cờ `is_external = 1`) với tầng chỉ mục vector kho chuẩn hóa, nên khi mở rộng lên > 100.000 bài chỉ cần thay lớp vector sang FAISS/Qdrant mà không phải sửa logic xếp hạng."*
