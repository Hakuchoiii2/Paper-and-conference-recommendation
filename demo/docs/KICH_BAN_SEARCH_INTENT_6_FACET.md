# Kịch bản Search Ngắn Gọn Theo 6 Khía cạnh (Đã Test Live Gemini)

> Toàn bộ từ khóa dưới đây đã được **test trực tiếp qua Gemini Intent Router (`src=llm_api`, độ tin cậy `0.90 – 1.00`)**. Chỉ cần gõ **1–3 từ khóa ngắn gọn** rồi bấm **Enter / Tìm kiếm**, AI sẽ tự động nhận diện đúng trường mong muốn.

---

## 1. Bảng Gõ Nhanh Khi Demo (1–3 từ, Đã Verify 100% PASS)

| Trường mục tiêu | Từ khóa gõ nhanh (chọn 1 từ bất kỳ) | Độ tin cậy Gemini | Mẹo nhớ nhanh |
|---|---|---:|---|
| **Tổng thể (`overall`)** | `DeepSeek-R1` · `Attention Is All You Need` · `Natural Language Processing` | `1.00` | Tên bài báo / Tên lĩnh vực rộng |
| **Vấn đề (`problem`)** | `hallucination` · `vanishing gradient` · `catastrophic forgetting` · `class imbalance` | `0.95 – 1.00` | Lỗi / hiện tượng xấu cần khắc phục |
| **Nhiệm vụ (`task`)** | `sentiment analysis` · `fake news detection` · `machine translation` · `object detection` | `0.95 – 1.00` | Bài toán đầu vào → đầu ra |
| **Phương pháp (`method`)** | `CNN` · `LoRA` · `RAG` · `contrastive learning` | `0.95` | Kiến trúc / kỹ thuật / thuật toán |
| **Bộ dữ liệu (`dataset`)** | `ImageNet` · `SQuAD` · `MS COCO` · `MNIST` | `1.00` | Tên tập dữ liệu / benchmark cụ thể |
| **Đóng góp (`contribution`)** | `theoretical bound` · `SOTA accuracy` · `faster inference` | `0.90 – 0.95` | Kết quả đột phá / chứng minh / tăng tốc |

> **Lưu ý tránh nhầm khi demo `contribution`:** Không nên gõ `new benchmark` (AI sẽ hiểu là `dataset`) hay `open-source framework` (AI hiểu là `overall`). Hãy dùng **`theoretical bound`**, **`SOTA accuracy`** hoặc **`faster inference`**.

---

## 2. Kịch bản Trình diễn 60 Giây Trước Hội đồng

Chỉ cần gõ lần lượt **6 từ khóa siêu ngắn** (mỗi từ 1–2 chữ) để hội đồng thấy nhãn màu tím nhảy đúng ngay lập tức:

1. Gõ **`DeepSeek-R1`** → **`Tổng thể (Overall)`** *(tên bài báo cụ thể — dùng `BO1–BO4`)*
2. Gõ **`hallucination`** → **`Vấn đề (Problem)`** *(vấn đề ảo giác LLM — mở bài sẽ bật `BF4 · Problem`)*
3. Gõ **`sentiment analysis`** → **`Nhiệm vụ (Task)`** *(nhiệm vụ phân tích cảm xúc — mở bài sẽ bật `BF4 · Task`)*
4. Gõ **`CNN`** (hoặc **`LoRA`**) → **`Phương pháp (Method)`** *(kiến trúc/kỹ thuật — mở bài sẽ bật `BF4 · Method`)*
5. Gõ **`SQuAD`** (hoặc **`ImageNet`**) → **`Bộ dữ liệu (Dataset)`** *(tập dữ liệu chuẩn — mở bài sẽ bật `BF4 · Dataset`)*
6. Gõ **`theoretical bound`** (hoặc **`faster inference`**) → **`Đóng góp (Contribution)`** *(đóng góp lý thuyết/tốc độ — mở bài sẽ bật `BF4 · Contribution`)*

---

## 3. Điểm Chốt Khi Giải Thích Cho Hội Đồng

- Khi bấm mở 1 bài báo từ kết quả search có nhãn khía cạnh (ví dụ vừa search **`CNN`** → `Method`), trang kết quả **tự động chuyển sang chế độ `BF4 · Method`** ($\beta G + (1-\beta)F_{\text{method}}$) để ưu tiên gợi ý các bài có cùng phương pháp/kiến trúc.
- Người dùng luôn có thể **bấm chọn thủ công** 1 trong 6 nút ngay dưới thanh tìm kiếm nếu muốn ghi đè quyết định của AI.
