# Hướng dẫn & Chiến lược Tối ưu Demo DS300 FacetRec trên Kaggle (GPU T4 x2)

Tài liệu này mô tả chi tiết cách triển khai phiên bản **`feat/demo_v3`** trên **Kaggle GPU T4 x2 (15GB × 2 = 30GB VRAM + 30GB System RAM)**, bao gồm quy trình chạy nhanh nhất bằng notebook [`kaggle_run_demo_hf_v3.ipynb`](kaggle_run_demo_hf_v3.ipynb), cơ chế **Multi-GPU Resident Pool**, và các phương án tối ưu khi demo bảo vệ.

---

## 1. Quy trình khuyên dùng: Direct Hugging Face Mode (`kaggle_run_demo_hf_v3.ipynb`)

Thay vì phải tạo và gắn các Kaggle Dataset Base Models khổng lồ (Part 1 / Part 2), nhánh `feat/demo_v3` tận dụng băng thông máy chủ Kaggle kèm **`HF_XET_HIGH_PERFORMANCE=1` (~500–600 MB/s)** để tải thẳng trọng số vào ổ SSD cục bộ `/tmp/local_models` trong khoảng **2.5–3 phút** (không tốn mạng cá nhân).

### Thiết lập trên Kaggle trước khi chạy
1. **Notebook options → Accelerator:** Chọn **`GPU T4 x2`** (2 × 15GB = 30GB VRAM).
2. **Notebook options → Internet:** Bật **`ON`** *(bắt buộc)*.
3. **Add Input → Datasets:** Chỉ cần gắn **duy nhất 1 Dataset** chứa 5 LoRA Adapter (`Qwen4B`, `Qwen8B`, `Qwen14B`, `Llama8B`, `Gemma9B`).
4. **Add-ons → Secrets** *(khai báo trong Kaggle Secrets, không hardcode vào notebook)*:
   - **`HF_TOKEN`** *(tùy chọn)*: dùng để tải 2 model gated `Llama-3.1-8B-Instruct` và `Gemma-2-9B-IT`. Nếu bỏ qua, notebook tự động chuyển sang nạp 3 model mở (`Qwen3-4B`, `Qwen3-8B`, `Qwen3-14B`).
   - **`OPENALEX_API_KEY`** *(khuyên dùng — miễn phí tại https://openalex.org/settings/api)*: tránh lỗi `HTTP 429` do dùng chung IP máy chủ Kaggle khi tìm kiếm bài mới trên OpenAlex *(backend cũng đã có sẵn cơ chế tự fallback sang arXiv API)*.
   - **`GEMINI_API_KEY`** *(khuyên dùng — Google AI Studio)*: bật **AI Search Intent Router** tự động nhận diện facet mục tiêu từ câu tìm kiếm (hỗ trợ nhiều key cách nhau bằng dấu phẩy `key1,key2`).
   - **`AWS_BEARER_TOKEN_BEDROCK`** & **`AWS_REGION`** *(tùy chọn dự phòng, mặc định `us-east-1`)*: dùng **Claude Haiku 4.5 / DeepSeek** trên AWS Bedrock khi Gemini hết quota hoặc khi chọn trực tiếp trên giao diện.

### Các thành phần được tải & chuẩn bị tự động
- **Mã nguồn:** Clone nhánh `feat/demo_v3` vào `/tmp/ds300_demo`.
- **5 Base LLM + 2 Dense Encoder:**
  - `Qwen/Qwen3-4B`, `Qwen/Qwen3-8B`, `Qwen/Qwen3-14B`, `meta-llama/Llama-3.1-8B-Instruct`, `google/gemma-2-9b-it`
  - `sentence-transformers/all-mpnet-base-v2` (Sentence-BERT, 768d)
  - `allenai/specter2_base` (SPECTER2, 768d)
- **Artifacts & Frontend:** Chạy `build_demo_artifacts.py`, build tĩnh React (`npm run build`), khởi chạy FastAPI trên cổng `8000` và mở link HTTPS công khai bằng Cloudflare Tunnel (`pycloudflared`).

---

## 2. Phương án thay thế: Đóng gói Base Models thành Kaggle Dataset (Chạy Offline nhanh)

Nếu muốn khởi động lại nhiều phiên mà không cần tải lại từ Hugging Face (hoặc không muốn dùng `HF_TOKEN` mỗi lần demo), bạn có thể đóng gói các thư mục snapshot trọng số thành Kaggle Dataset rồi trỏ các biến môi trường `BASE_MODEL_*` vào `/kaggle/input/...`.

### 4 điều kiện để nạp từ `/kaggle/input` không bị lỗi
1. **Trỏ đúng thư mục Snapshot phẳng (có `config.json` nằm trực tiếp bên trong):**
   - Hàm `_resolve_base_model_name()` trong `model_runner.py` đọc `BASE_MODEL_QWEN4B`, `BASE_MODEL_QWEN8B`, `BASE_MODEL_QWEN14B`, `BASE_MODEL_LLAMA8B`, `BASE_MODEL_GEMMA9B`.
   - Khi biến môi trường trỏ tới thư mục tồn tại trên đĩa, `transformers` nạp thẳng `local_files_only=True` và bỏ qua bước kiểm tra `HF_TOKEN`.
   - **Tránh bẫy read-only:** Không trỏ vào thư mục `hub/` gốc của Hugging Face Cache trong `/kaggle/input` (vì phân vùng này là read-only, `huggingface_hub` sẽ lỗi khi tạo file `.lock`); hãy trỏ sâu tới đúng thư mục snapshot chứa `config.json` và `*.safetensors`.
2. **Đủ 5 LoRA Adapter trong `ADAPTER_ROOT`:** `Qwen4B`, `Qwen8B`, `Qwen14B`, `Llama8B`, `Gemma9B` (mỗi thư mục có `adapter_config.json` và `adapter_model.safetensors`).
3. **Dense Encoders (`SBERT_MODEL_PATH` & `SPECTER2_MODEL_PATH`):** Có thể gói kèm `all-mpnet-base-v2` (~420MB) và `specter2_base` (~440MB) vào Dataset để khởi động offline 100%.
4. **Tự động kiểm tra VRAM:** `ModelRunnerManager.is_local_runnable()` tự đọc tổng VRAM thực tế — local 4GB chỉ mở `Qwen3-4B`, Kaggle T4 x2 (30GB) tự động mở khóa **5/5 model**.

```text
/kaggle/input/ds300-base-models/
├── Qwen3-4B/                # config.json, model-*.safetensors, tokenizer.json...
├── Qwen3-8B/
├── Qwen3-14B/
├── Llama-3.1-8B-Instruct/
├── Gemma-2-9B-IT/
├── all-mpnet-base-v2/       # modules.json, config.json, model.safetensors...
└── specter2_base/           # config.json, model.safetensors...
```

---

## 3. Phân bổ VRAM trên Kaggle T4 x2 (15GB × 2 = 30GB)

### Bảng ước tính VRAM thực tế (4-bit NF4 + LoRA + KV-Cache)

| Model | Tham số | VRAM 4-bit NF4 (Weights) | VRAM FP16 | + KV-Cache khi sinh JSON (~1024 tok) |
|---|---|---|---|---|
| `Qwen3-4B` | 4B | ~3.0 GB | ~8.2 GB | +0.5 GB |
| `Qwen3-8B` | 8B | ~5.6 GB | ~16.2 GB | +0.8 GB |
| `Llama3.1-8B` | 8B | ~5.6 GB | ~16.2 GB | +0.8 GB |
| `Gemma2-9B` | 9B | ~6.4 GB | ~18.5 GB | +1.0 GB |
| `Qwen3-14B` | 14B | ~9.6 GB | ~28.5 GB | +1.2 GB |
| `Sentence-BERT (all-mpnet-base-v2)` | 110M | — | ~0.45 GB | ~0.1 GB |
| `SPECTER2 (specter2_base)` | 110M | — | ~0.44 GB | ~0.1 GB |
| **Tổng 5 LLM (4-bit)** | — | **~30.2 GB** | **~87.6 GB** | **+1.5 GB (khi chạy)** |

### Cấu hình đã chốt trong Backend, Frontend & `kaggle_run_demo_hf_v3.ipynb`
- **Không nạp cả 5 LLM vào VRAM cùng lúc** vì riêng trọng số 4-bit đã ~30.2GB, cộng CUDA context (~0.5GB/GPU) và KV-Cache sẽ gây OOM.
- **4 LLM thường trú (Chuyển đổi 0 giây cho 4/5 model):**
  - **GPU 0 (15GB):** `Qwen3-4B` (~3.0GB) + `Qwen3-8B` (~5.6GB) + `Sentence-BERT all-mpnet-base-v2` (~0.45GB) ≈ **9.1 GB / 15 GB** (dư ~5.9GB cho KV-Cache và `SPECTER2` khi bật).
  - **GPU 1 (15GB):** `Llama3.1-8B` (~5.6GB) + `Gemma2-9B` (~6.4GB) ≈ **12.0 GB / 15 GB**.
  - **Khi chọn `Qwen3-14B` (~9.6GB):** Trọng số đã nằm sẵn trên SSD `/tmp/local_models`; backend tự động giải phóng model ít dùng nhất (**LRU**) trên **GPU 1** rồi nạp `Qwen3-14B` (~15–20 giây), **GPU 0 (`Qwen3-4B` + `Qwen3-8B`) vẫn giữ nguyên không bị ảnh hưởng**.
- **An toàn đa luồng & khóa từng GPU (`model_runner.py` & `service.py`):**
  - Mỗi GPU có lock riêng (`_gpu_locks[gpu_id]`): cấm suy luận trên GPU đang nạp model, nhưng vẫn cho phép chạy model ở GPU còn lại.
  - Khóa `HF_IMPORT_LOCK` đồng bộ quá trình import `transformers` / `sentence_transformers` giữa luồng warmup `sbert-mpnet` lúc khởi động và luồng `load_model`.
- **Hiển thị 3 trạng thái trong ngăn Hệ thống (`SystemDrawer`):**
  - 🟢 **`Đang dùng • GPU X`**: Model đang active.
  - 🔵 **`Sẵn sàng (0s) • GPU X`**: Đã thường trú trong VRAM, đổi sang tức thì không cần nạp lại.
  - ⚪ **`Chưa nạp`**: Nằm ngoài VRAM, bấm nạp sẽ tự giải phóng LRU trên GPU đích nếu thiếu bộ nhớ.

---

## 4. Bảng chọn nhanh cấu hình theo kịch bản sử dụng

| Kịch bản | GPU 0 (15GB) | GPU 1 (15GB) | Phù hợp khi |
|---|---|---|---|
| **Mặc định đa dạng 4 họ/cỡ model** *(trong `kaggle_run_demo_hf_v3.ipynb`)* | `Qwen3-4B` + `Qwen3-8B` + `SBERT` | `Llama3.1-8B` + `Gemma2-9B` | Demo bảo vệ & So sánh trực tiếp 4 LLM đổi 0 giây; nạp thêm `Qwen3-14B` khi cần |
| **Không dùng `HF_TOKEN` (3 model Qwen)** | `Qwen3-4B` + `Qwen3-8B` + `SBERT` | `Qwen3-14B` | Không cần token gated model, cả 3 cỡ 4B/8B/14B thường trú 0 giây |
| **Ưu tiên tốc độ FP16 cho Qwen3-4B** | `Qwen3-4B` (**FP16**, ~8.2GB) + `SBERT` | `Qwen3-14B` (4-bit, ~9.6GB) | Phản hồi OpenAlex/Manuscript nhanh ~2–3s/bài nhờ Tensor Core FP16 của T4 |

---

## 5. Ý tưởng mở rộng (Roadmap tối ưu thêm)

1. **Chạy song song 2 GPU ở trang So sánh Extractor (`ComparePage`):** Khi so sánh 2 model nằm trên 2 GPU khác nhau (ví dụ `Qwen3-4B` ở GPU 0 vs `Llama3.1-8B` ở GPU 1), có thể dispatch 2 thread chạy song song để giảm ~40–50% thời gian chờ.
2. **Pre-quantized Checkpoint (AWQ / GPTQ / 4-bit):** Giảm dung lượng lưu trữ khi đóng gói Dataset từ ~85GB xuống ~25–30GB và tăng tốc độ nạp từ đĩa lên GPU 2–3×.
3. **CPU Warm Offload (30GB System RAM):** Khi swap model thứ 5, offload tạm model bị evict sang CPU RAM thay vì xóa hoàn toàn để giảm thời gian chuyển lại.
