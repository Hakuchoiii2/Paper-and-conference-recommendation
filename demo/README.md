# DS300 FacetRec — Demo Web App (`feat/demo_v3`)

Ứng dụng web toàn diện hỗ trợ **tra cứu & gợi ý bài báo cá nhân hóa đa khía cạnh**, **nhận diện ý định tìm kiếm bằng AI (Search Intent Router)**, **trích xuất 5 facet khoa học có dẫn chứng bằng QLoRA LLM**, **gợi ý hội nghị phù hợp** và **so sánh đa LLM Extractor**.

---

## 1. Giới thiệu tổng quan

Các hệ thống tìm kiếm học thuật truyền thống thường gộp toàn bộ abstract thành một vector đơn lẻ, làm mờ các khía cạnh nghiên cứu quan trọng. **DS300 FacetRec** phân tách mỗi bài báo thành **5 facet cốt lõi kèm câu bằng chứng nguyên văn**:
- **Problem:** Vấn đề nghiên cứu cần giải quyết.
- **Task:** Nhiệm vụ cụ thể của bài báo.
- **Method:** Phương pháp hoặc mô hình đề xuất.
- **Dataset:** Dữ liệu, ngữ liệu hoặc benchmark sử dụng.
- **Contribution:** Đóng góp chính được công bố.

### Các tính năng chính trên nhánh `feat/demo_v3`
1. **Tra cứu bài báo & Feed cá nhân hóa (`ExplorePage`)**:
   - Tìm kiếm trên **4,210 bài báo chuẩn hóa (Local KB)** và **bài báo mới ngoài kho qua OpenAlex API** *(tự động fallback sang arXiv khi OpenAlex bị giới hạn rate limit)*.
   - **AI Search Intent Router**: Tự động phân tích câu truy vấn tự nhiên để xác định facet mục tiêu (`problem`, `task`, `method`, `dataset`, `contribution`, hoặc `overall`), hỗ trợ chuỗi nhiều provider dự phòng (**Gemini**, **AWS Bedrock Claude Haiku 4.5 / DeepSeek**, OpenAI, OpenRouter, Groq...).
   - **Hồ sơ đọc 5-Facet cá nhân hóa (`SQLite`)**: Ghi nhận bài đã đọc/phân tích (bao gồm cả bài OpenAlex/Manuscript gắn cờ cô lập `is_external = 1`) để cập nhật feed gợi ý theo thời gian thực.
2. **Phân tích Manuscript & Gợi ý đa khía cạnh (`InputPage` → `AnalysisResultPage`)**:
   - Hỗ trợ **Mẫu có sẵn** (168 bài Test sạch 2016–2019 × đủ 5/5 đầu ra LLM thật) và **Chế độ Trực tiếp (Live QLoRA LLM)** cho bản thảo mới hoặc bài từ OpenAlex.
   - Đổi nóng **3 bộ Encoder** đồng bộ với thực nghiệm Exp B & Conference: **`Sentence-BERT (all-mpnet-base-v2)`**, **`SPECTER2 (allenai/specter2_base)`**, và **`TF-IDF`**.
   - Đổi nóng công thức xếp hạng Bài báo (**`BO1–BO4`**, **`BF4`** theo từng facet) và **7 phương pháp gợi ý Hội nghị** trên 30 hội nghị (602 bài lịch sử sạch, 0% data leak).
3. **So sánh Đa LLM Extractor (`ComparePage`)**:
   - Đối chiếu đầu ra 5-facet trực quan giữa 5 mô hình (**`Qwen3-4B`**, **`Qwen3-8B`**, **`Qwen3-14B`**, **`Llama3.1-8B`**, **`Gemma2-9B`**) ở cả chế độ Mẫu có sẵn lẫn Live tuần tự trên GPU.
4. **Quản lý Hệ thống & Multi-GPU Resident Pool (`SystemDrawer`)**:
   - Tự động nhận diện phần cứng (Local GPU 4GB / Kaggle T4 x2 30GB), hỗ trợ giữ thường trú nhiều model trên 2 GPU để chuyển đổi trong **0 giây**, cơ chế LRU eviction theo từng GPU và khóa đồng bộ chống xung đột khi nạp/suy luận.

*(Chi tiết kiến trúc lưu trữ SQLite + In-Memory `.npz` xem tại [docs/KIEN_TRUC_HE_THONG_DEMO.md](docs/KIEN_TRUC_HE_THONG_DEMO.md)).*

---

## 2. Cấu trúc thư mục

```text
demo/
├── .env.example                    # File mẫu cấu hình môi trường (copy thành demo/.env)
├── README.md                       # Tài liệu hướng dẫn chạy Local & Kaggle (file này)
├── kaggle_demo.md                  # Chiến lược triển khai & tối ưu VRAM trên Kaggle T4 x2
├── kaggle_run_demo_hf_v3.ipynb     # Notebook chạy Full Demo trên Kaggle (chỉ cần 1 Dataset Adapter)
├── docs/                           # Tài liệu kiến trúc & giới thiệu chức năng
│   ├── GIOI_THIEU_CHUC_NANG.md
│   ├── KIEN_TRUC_HE_THONG_DEMO.md
│   └── KICH_BAN_SEARCH_INTENT_6_FACET.md
├── frontend/                       # React + TypeScript + Vite + Tailwind CSS
│   ├── src/
│   │   ├── components/             # Layout, SystemDrawer, ProfileDrawer, FacetBadge...
│   │   ├── constants/              # Nhãn & mã màu 5 facet
│   │   ├── context/                # SystemContext (API runtime, model pool, polling)
│   │   ├── pages/                  # 7 trang nghiệp vụ:
│   │   │   ├── ExplorePage.tsx            # Trang chủ: Tra cứu, AI Intent & Feed cá nhân hóa
│   │   │   ├── ExplorePaperDetailPage.tsx # Chi tiết bài báo Local / OpenAlex + kích hoạt phân tích
│   │   │   ├── InputPage.tsx              # Phân tích Manuscript (Mẫu có sẵn / Nhập tay)
│   │   │   ├── AnalysisResultPage.tsx     # Kết quả 5-Facet + Xếp hạng Bài báo & Hội nghị
│   │   │   ├── PaperDetailPage.tsx        # Chi tiết bài báo & đối chiếu từng facet
│   │   │   ├── ConferenceDetailPage.tsx   # Chi tiết hội nghị & bài lịch sử đại diện
│   │   │   └── ComparePage.tsx            # So sánh tuần tự 5 LLM Extractor
│   │   ├── services/api/           # HttpApiClient gọi /api/v1/*
│   │   └── types/                  # TypeScript API contracts
│   └── dist/                       # Bản build tĩnh (dùng cho chế độ 1 cổng / Kaggle)
├── backend/                        # FastAPI server phục vụ /api/v1/* + SPA tĩnh
│   ├── main.py                     # Khởi tạo FastAPI, lifespan warmup sbert-mpnet & endpoints
│   ├── service.py                  # Quản lý artifacts, dense encoders (SBERT/SPECTER2) & ranking
│   ├── model_runner.py             # Multi-GPU LRU Resident Pool, QLoRA 4-bit & khóa đồng bộ
│   ├── explore_engine.py           # Feed cá nhân hóa SQLite, OpenAlex API + fallback arXiv
│   ├── intent_router.py            # AI Search Intent Router (Gemini / AWS Bedrock / ...)
│   ├── prompts/                    # Prompt hệ thống cho Search Intent Router
│   ├── schemas.py                  # Pydantic schemas khớp 1:1 với Frontend
│   ├── requirements.txt            # Thư viện nền (FastAPI, Uvicorn, Pydantic, sklearn...)
│   └── requirements-llm.txt        # Thư viện GPU LLM (PyTorch, transformers, peft, bitsandbytes...)
└── script/
    └── build_demo_artifacts.py     # Tái tạo _local/demo_artifacts/ & ma trận SBERT + SPECTER2
```

---

## 3. Hướng dẫn chạy & tái lập trên máy cục bộ (Local)

Hệ thống tái lập hoàn toàn từ dữ liệu gốc trong repo và hỗ trợ 2 chế độ:
- **Chế độ nhẹ (Không cần GPU / không cần `_local/adapter/`):** Đặt `ENABLE_REAL_LLM=false` trong `demo/.env`. Chạy đầy đủ 100% tính năng cho 4,210 bài Local KB, 168 bài Test sạch × 5 LLM thật (`InputPage` & `ComparePage`), chế độ Toàn văn (`Whole-Text`), OpenAlex + AI Search Intent và đủ 3 encoder (`Sentence-BERT`, `SPECTER2`, `TF-IDF`).
- **Chế độ Live GPU LLM (GPU NVIDIA ≥ 4GB VRAM + có `_local/adapter/`):** Đặt `ENABLE_REAL_LLM=true` và `LOAD_IN_4BIT=true` để trích xuất 5-facet trực tiếp bằng `Qwen3-4B + LoRA` cho bài OpenAlex mới hoặc manuscript nhập tay.

### Bước 1: Tạo file cấu hình `demo/.env`
```powershell
cd demo
copy .env.example .env
```
Các biến quan trọng nên kiểm tra trong `demo/.env`:
- `ENABLE_REAL_LLM`: `true` (nếu có GPU + `_local/adapter/`) hoặc `false` (chạy nhẹ không cần GPU).
- `OPENALEX_API_KEY` *(khuyên dùng, miễn phí tại https://openalex.org/settings/api)*: tránh lỗi HTTP 429 khi tìm bài mới.
- `GEMINI_API_KEY` và/hoặc `AWS_BEARER_TOKEN_BEDROCK`: bật **AI Search Intent Router** phân tích facet mục tiêu tự động.

### Bước 2: Cài thư viện & Sinh bộ dữ liệu Demo (`_local/demo_artifacts/`) — Bắt buộc lần đầu
Chạy từ thư mục gốc của repo:
```powershell
pip install -r demo\backend\requirements.txt
# (Tùy chọn) Chỉ cài thêm nếu bật ENABLE_REAL_LLM=true trên GPU NVIDIA:
# pip install -r demo\backend\requirements-llm.txt

python demo\script\build_demo_artifacts.py
```
Script tự động đọc dữ liệu từ `paper-and-conference-recommendation-experiments/data/` và sinh ra `_local/demo_artifacts/`:
- `paper_corpus.jsonl`: 4,210 bài báo kèm 5 facets thật từ Exp A.
- `conference_train_pool.jsonl` & `conference_catalog.json`: 602 bài Train (1982–2015) & 30 hội nghị sạch (0% data leak).
- `demo_examples.json`: 168 bài Test sạch (2016–2019) kèm đủ **5/5 đầu ra LLM thật**.
- Ma trận vector 6 trường (`whole_text` + 5 facets) cho **`Sentence-BERT (all-mpnet-base-v2)`** và **`SPECTER2 (allenai/specter2_base)`** *(nếu chưa có sẵn trong `_local/models/`, script sẽ tự tải từ Hugging Face)*.

---

### Cách A: Chế độ Phát triển (2 Terminal — Khuyên dùng khi code/test)

* **Terminal 1 — Backend FastAPI:**
  ```powershell
  cd demo\backend
  uvicorn main:app --reload --host 0.0.0.0 --port 8000
  ```
* **Terminal 2 — Frontend Vite:**
  ```powershell
  cd demo\frontend
  npm install
  npm run dev
  ```
Truy cập **`http://localhost:5173`** (Vite tự proxy `/api/v1` sang cổng `8000`).

### Cách B: Chế độ 1 Cổng duy nhất (Production / Giống Kaggle)
```powershell
cd demo\frontend
npm install
npm run build

cd ..\backend
uvicorn main:app --host 0.0.0.0 --port 8000
```
Truy cập **`http://localhost:8000`**.

---

## 4. Quản lý Mô hình Extractor

Hệ thống hỗ trợ nạp linh hoạt 5 mô hình Extractor QLoRA:
1. **`Qwen3-4B-Instruct`** (tối thiểu ~4GB VRAM — chạy mượt trên RTX 3050 / 3050 Ti 4GB)
2. **`Qwen3-8B-Instruct`** (tối thiểu 8GB VRAM)
3. **`Llama-3.1-8B-Instruct`** (tối thiểu 8GB VRAM)
4. **`Gemma-2-9B-IT`** (tối thiểu 9GB VRAM)
5. **`Qwen3-14B-Instruct`** (tối thiểu 16GB VRAM)

- Trên máy GPU ≤ 6.5GB VRAM, backend tự động giữ `Sentence-BERT` / `SPECTER2` trên CPU để nhường toàn bộ VRAM cho LLM 4-bit.
- Có thể trỏ trực tiếp snapshot đã tải sẵn trên đĩa qua các biến `BASE_MODEL_QWEN4B`, `BASE_MODEL_QWEN8B`, `BASE_MODEL_QWEN14B`, `BASE_MODEL_LLAMA8B`, `BASE_MODEL_GEMMA9B` và `ADAPTER_ROOT` trong `demo/.env`.
- Mở nút **Hệ thống** ở góc trên bên phải để nạp hoặc chuyển nhanh giữa các model đang thường trú trong VRAM.

---

## 5. Chạy Full Demo trên Kaggle (GPU T4 x2)

Để chạy bản đầy đủ **5/5 LLM thật** (4 model thường trú đổi trong 0 giây) kèm đường hầm HTTPS công khai qua Cloudflare Tunnel:
1. Import notebook **[`demo/kaggle_run_demo_hf_v3.ipynb`](kaggle_run_demo_hf_v3.ipynb)** lên Kaggle.
2. Chọn **Accelerator: `GPU T4 x2`** và bật **Internet: `ON`**.
3. Gắn duy nhất **1 Dataset Adapter** (`adapter_4_conference_recommendation`), khai báo Secrets (`HF_TOKEN`, `OPENALEX_API_KEY`, `GEMINI_API_KEY`, `AWS_BEARER_TOKEN_BEDROCK` nếu dùng) và chạy tuần tự các cell.

Xem hướng dẫn chi tiết, cấu trúc VRAM 2 GPU và các lưu ý tối ưu tại **[`demo/kaggle_demo.md`](kaggle_demo.md)**.
