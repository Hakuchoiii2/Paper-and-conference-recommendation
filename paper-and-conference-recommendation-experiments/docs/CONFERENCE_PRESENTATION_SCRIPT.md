> **LEGACY · Phiên bản trước split clean Validated Silver.** Xem [tài liệu dùng cho báo cáo DS300](../results/conference_multifacet_v1/run_001/README.md).

# KỊCH BẢN BÁO CÁO & PHÂN TÍCH KẾT QUẢ NHÁNH HỘI NGHỊ (THUẦN `5 FACETS`)

> Tự động trích xuất số liệu thực đo từ `results/conference_recommendation_v2/*.json` theo luồng [CONFERENCE_MASTER_REPORT_BERT_SPECTER2.md](CONFERENCE_MASTER_REPORT_BERT_SPECTER2.md).

---

## Slide 1: Bối cảnh & Hệ quy chiếu Sạch (`Exp A` → `Exp B` → `Conference`)
- **Lời dẫn:** "Thưa thầy/cô và hội đồng, mục tiêu của nhánh Hội nghị là trả lời câu hỏi: *Bản thân biểu diễn `5 Facets` (problem, task, method, dataset, contribution) đứng độc lập — không trộn `Full-text` — giúp ích cho khuyến nghị hội nghị trong điều kiện nào và suy giảm vì nguyên nhân gì?*"
- **Luồng kế thừa chặt chẽ:**
  - Ở **Exp A**, 5 Raw LLMs bóc tách 5 facets (`Gemma-9B` cao nhất với Micro-F1 `68.18%`, Macro-F1 `70.39%`; `Qwen-8B` đạt `66.73%` / `67.67%`).
  - Ở **Exp B** (tìm bài báo liên quan), `5 Facets` với bộ trọng số khóa $\mathbf{w}_{\text{Exp B}}^* = (0.40, 0.20, 0.20, 0.10, 0.10)$ thắng áp đảo `Full-text` (`nDCG@10 = 0.9124` vs `0.7104`).
  - Sang **Conference**, toàn bộ thiết lập được khóa chống rò rỉ: `602` bài Train ($\le 2015$) cố định index `Qwen-8B (Raw)`, `168` bài Test ($2016\text{--}2019$, đã loại `18` bài trùng Adapter Exp A), `NO Validated Silver`, và chỉ chọn siêu tham số trên `5-Fold Stratified CV` (`seed=42`).

---

## Slide 2: Kết quả Tổng thể — Nghịch lý Chuyển giao & Bước nhảy `SPECTER2` (Bảng 1)
- **Câu hỏi khoa học:** Mang nguyên công thức thắng ở Exp B sang Hội nghị trên `BERT` (đa miền) và `SPECTER2` (khoa học), `5 Facets` đứng độc lập có thắng `Full-text` không?
- **Số liệu thực đo:**
  - Trên **BERT (768d)**: `Full-text (temp_softmax)` đạt **52.38% Hit@3** (`MRR 0.4302`), vượt `Equal-weight` (44.64%) và `Locked w*_ExpB` (41.07%, `MRR 0.3401`).
  - Khi nâng cấp sang **SPECTER2 (768d)**: `Locked w*_ExpB` nhảy vọt **+11.90 pp** Hit@3 (41.07% → **52.98%**, `MRR 0.4095`), vượt `Equal-weight` (50.60%) và **không còn khác biệt có ý nghĩa thống kê về Hit@3** so với `Full-text` (55.95%, `McNemar p = 0.4869`).
  - Ngoài ra, `SPECTER2 Full-text + prior_norm` đẩy `Tail Hit@3` lên **33.33%**.
- **Kết luận chuyển ý:** *Encoder khoa học giúp `5 Facets` thu hẹp gần hết khoảng cách với `Full-text`, nhưng trên tổng thể `Full-text` vẫn dẫn trước. Trước khi tìm nguyên nhân, ta kiểm tra xem nội tại hàm chấm điểm `5 Facets` có ổn định không.*

---

## Slide 3: Kiểm chứng Nội tại — Tái chuẩn hóa Động & Cross-LLM (Bảng 2 & Bảng 3)
- **Câu hỏi 1 (Bảng 2):** Xử lý facet bị khuyết bằng `Dynamic Renormalization` có tốt hơn `Zero-Imputation` không?
  - Trên **SPECTER2** (`analysis_specter2.json`): nếu bỏ tái chuẩn hóa động (dùng `Zero-Imputation`), `Test Hit@3` tụt tới **-7.74 pp** (52.98% → 45.24%, MRR `0.4064` → `0.3836`). Trong các facet, khử `Contribution` (47.62%) và `Task` (48.21%) gây sụt mạnh nhất (tương đồng với mức sụt `-2.98 pp` đã đối soát trên BERT ở báo cáo IEEE).
- **Câu hỏi 2 (Bảng 3, `Query-Side Substitution`):** Đổi 5 LLMs ở đầu vào bài mới thì sao?
  - Khi tổng hợp theo **`Facet-First`** (tính điểm từng khía cạnh cho hội nghị trước thay vì `Paper-First`), tương quan hạng `Spearman` với chất lượng trích xuất `Exp A` đạt **$\rho = +0.9000$** (`BERT`: Micro-F1 → MRR, `p=0.0833`) và **$\rho = +0.9000$** (`SPECTER2`: Macro-F1 → Hit@3, `p=0.0833`; `Paper-First` Micro-F1 → MRR cũng đạt `+0.9000`).

---

## Slide 4: Giải phẫu 3 Nguyên nhân Khiến `5 Facets` Thuần túy Suy giảm ở Tổng thể
- **Nguyên nhân 1 — Mất ngữ cảnh toàn văn (`Concat-5-Facets`):**
  - Ghép 5 facets thành 1 chuỗi khiến `Hit@3` rơi **-5.95 pp** trên BERT và **-2.38 pp** trên SPECTER2 (*Information Loss*), làm yếu định tuyến liên ngành (`Cross-Discipline`). Tuy nhiên trên SPECTER2, cấu trúc `Facet-First` gỡ lại được **+1.19 pp**.
- **Nguyên nhân 2 — Lệch pha trọng số $\mathbf{w}_{\text{Exp B}}^*$ (`Single-Facet`):**
  - `problem` bị khóa trọng số `0.40` từ Exp B, nhưng trên Hội nghị chỉ phủ **45.8%** và đạt đơn lẻ **32.14%** (BERT) / **32.14%** (SPECTER2). Ngược lại, `task` (phủ **98.8%**) đạt tới **50.60%** trên SPECTER2 và `method` (phủ **98.2%**) đạt **45.83%**.
- **Nguyên nhân 3 — Nút thắt mật độ lịch sử (`Subsampling`):**
  - Khi hội nghị chỉ có $N_v = 3\text{--}5$ bài (nhóm `Tail`), `Facet-First` tụt xuống **0.50%–3.19%** (BERT) và **3.70%–9.75%** (SPECTER2). Chỉ từ $N_v \ge 10\text{--}20$, `Facet-First` trên SPECTER2 mới hồi phục sát `Full-text` (**44.87%** vs **45.71%**).

---

## Slide 5: Khi nào `5 Facets` Thuần túy ĐÁNH BẠI `Full-text`? (`Intra-Discipline` + `Venue-Aligned`)
- **Câu hỏi phản biện:** *Nếu gỡ bỏ khóa cứng `problem = 0.40` và chỉ giữ biểu diễn thuần `5 Facets` (không trộn `Full-text`), `5 Facets` có thắng được `Full-text` ở vùng nhập nhằng nội ngành không?*
- **Kết quả thực chứng (`Venue-Aligned = equal_weight 0.20×5` thắng 5-Fold CV):**
  - Trên tập `Intra-Discipline` của **BERT** ($n=87$): `Facet-First (Venue-Aligned)` đạt **59.77% Hit@3**, **vượt `Full-text` (57.47%, +2.30 pp)**!
  - Trên tập `Intra-Discipline` của **SPECTER2** ($n=103$): `Facet-First (Venue-Aligned)` đạt **59.22% Hit@3** (`MRR 0.4330`), **đánh bại trực diện `Full-text` (52.43% Hit@3, +6.80 pp)** mà **không cần trộn thêm `Full-text`**!
- **Bằng chứng cấu trúc nhãn (`Shuffle-Facet Ablation`):**
  - Giữ nguyên 100% chữ và vector dưới trọng số đều `0.20×5`, chỉ tráo ngẫu nhiên 5 nhãn facet khiến `Hit@3` rơi ngay **-3.21 pp** trên BERT và **-8.33 pp** trên SPECTER2 — chứng minh sức mạnh đến từ **đúng vai trò ngữ nghĩa của từng slot facet**, không phải chỉ lọc từ khóa.

---

## Slide 6: Kết luận Chốt Hạ cho Hội đồng
1. **5 Facets KHÔNG thay thế toàn diện `Full-text` ở định tuyến liên ngành (`Cross-Discipline`) và hội nghị hiếm (`Tail`, $N_v \le 5$)** do *mất ngữ cảnh câu* (`Information Loss`) và *độ thưa bể mẫu*.
2. **5 Facets đứng độc lập THẮNG `Full-text` tại vùng nhập nhằng nội ngành (`Intra-Discipline`) trên hội nghị đủ mật độ (`Head`)** — vượt **+6.80 pp** trên SPECTER2 và **+2.30 pp** trên BERT khi giải phóng khỏi sự lệch pha `problem = 0.40` của Exp B và tổng hợp đúng theo **`Facet-First`**.
3. **Ba nguyên tắc kỹ thuật bắt buộc cho hệ thống dùng 5 Facets:** (i) dùng Scientific Encoder (`SPECTER2`), (ii) tổng hợp `Facet-First` + `Dynamic Renormalization`, và (iii) tái hiệu chỉnh trọng số ưu tiên `task`/`method` cho bài toán Hội nghị thay vì bê nguyên trọng số `problem = 0.40` của bài toán tìm bài báo.
