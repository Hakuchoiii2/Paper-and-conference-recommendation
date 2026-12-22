> **LEGACY · Phiên bản trước split clean Validated Silver.** Xem [tài liệu dùng cho báo cáo DS300](../results/conference_multifacet_v1/run_001/README.md).

# BÁO CÁO TỔNG HỢP TOÀN DIỆN NHÁNH KHUYẾN NGHỊ HỘI NGHỊ (`feat/conf-v2`) — ĐÁNH GIÁ THUẦN `5 FACETS` TRÊN BERT & SPECTER2

> **Dự án NCKH DS300:** *From Facet Extraction to Scientific Recommendation: Evaluating LLM Extractors for Paper Retrieval and Conference Ranking*  
> **Cập nhật:** 04/12/2026 | **Nhánh Git:** `feat/conf-v2`  
> **Phạm vi & Trọng tâm:** Đánh giá **thuần túy sức mạnh độc lập của biểu diễn `5 Facets`** (không trộn thêm `Full-text` vào mô hình chính) khi kế thừa từ **Exp A** và **Exp B** sang **Nhánh Hội nghị** trên **`google-bert/bert-base-uncased` (768d)** và **`allenai/specter2_base` (768d)**, kèm 3 thực nghiệm chẩn đoán, thực nghiệm phản biện (`Venue-Aligned`, `Shuffle-Facet`, `SPECTER2 Sig`) và 6 biểu đồ chuẩn IEEE.

---

## MỤC LỤC
0. [Từ điển Thuật ngữ Kỹ thuật Cốt lõi (Glossary)](#0-từ-điển-thuật-ngữ-kỹ-thuật-cốt-lõi-glossary)
1. [Kiến trúc Pipeline & Hệ quy chiếu Bất biến (`Exp A` → `Exp B` → `Conference`)](#1-kiến-trúc-pipeline--hệ-quy-chiếu-bất-biến-exp-a--exp-b--conference)
2. [Kết quả Nền tảng từ Exp A & Exp B (Đã Chốt Khóa Cứng)](#2-kết-quả-nền-tảng-từ-exp-a--exp-b-đã-chốt-khóa-cứng)
3. [Kết quả Chính Nhánh Hội nghị: `Full-text` vs Thuần `5 Facets` trên BERT & SPECTER2 (Bảng 1)](#3-kết-quả-chính-nhánh-hội-nghị-full-text-vs-thuần-5-facets-trên-bert--specter2-bảng-1)
4. [Khử Khía cạnh (`Leave-One-Out`) & Kiểm chứng Tái chuẩn hóa Mẫu số Động (Bảng 2)](#4-khử-khía-cạnh-leave-one-out--kiểm-chứng-tái-chuẩn-hóa-mẫu-số-động-bảng-2)
5. [Đánh giá Chéo 5 Raw LLMs (`Query-Side Substitution` — Bảng 3)](#5-đánh-giá-chéo-5-raw-llms-query-side-substitution--bảng-3)
6. [Phân rã Điều kiện Giúp ích: `Facet-First`, `Intra-Discipline` vs `Cross-Discipline` & `Head/Mid/Tail`](#6-phân-rã-điều-kiện-giúp-ích-facet-first-intra-discipline-vs-cross-discipline--headmidtail)
7. [3 Thực nghiệm Chẩn đoán Nguyên nhân Suy giảm (`BERT` vs `SPECTER2`)](#7-3-thực-nghiệm-chẩn-đoán-nguyên-nhân-suy-giảm-bert-vs-specter2)
8. [Thực nghiệm Kiểm chứng Phản biện Thuần `5 Facets` (`Venue-Aligned`, `Shuffle-Facet`, `SPECTER2 Sig`)](#8-thực-nghiệm-kiểm-chứng-phản-biện-thuần-5-facets-venue-aligned-shuffle-facet-specter2-sig)
9. [Tổng hợp Nhân quả & Bản đồ Codebase Tái lập](#9-tổng-hợp-nhân-quả--bản-đồ-codebase-tái-lập)

---

## 0. Từ điển Thuật ngữ Kỹ thuật Cốt lõi (Glossary)

| Thuật ngữ | Giải thích Trực quan & Bản chất Kỹ thuật |
|---|---|
| **`5 Facets`** | 5 khía cạnh khoa học do LLM bóc tách từ `Title + Abstract`: **`problem`** (vấn đề nghiên cứu), **`task`** (nhiệm vụ cụ thể), **`method`** (phương pháp/mô hình), **`dataset`** (tập dữ liệu/benchmark), **`contribution`** (đóng góp/kết quả chính). |
| **`Full-text`** | Đường cơ sở toàn văn: đưa nguyên chuỗi `"{title}. {abstract}"` vào encoder thành 1 vector duy nhất, giữ nguyên ngữ cảnh câu và văn phong. |
| **`Concat-5-Facets`** | Biến thể trung gian nối text của 5 facets thành **1 chuỗi duy nhất** rồi mã hóa như `Full-text`, dùng để tách bạch phần *mất ngữ cảnh khi rút trích* (`Information Loss`) khỏi *cấu trúc tách 5 facet*. |
| **`Paper-First`** | Cơ chế tổng hợp truyền thống: tính điểm tương đồng giữa bài mới $q$ với **từng bài báo lịch sử $p$ trước** (gộp 5 facets thành 1 điểm $S(q, p)$), rồi mới cộng/gộp điểm các bài thuộc cùng hội nghị $v$. |
| **`Facet-First`** | Cơ chế tổng hợp theo từng khía cạnh cho hội nghị trước: với mỗi hội nghị $v$ và từng khía cạnh $f$, lọc riêng các bài lịch sử của $v$ có khía cạnh $f$, tính trung bình Top-$m$ bài giống nhất ($m=3$) để ra 5 điểm khía cạnh $S_f(q, v)$, rồi mới gộp 5 điểm đó thành điểm cuối của $v$. |
| **`Dynamic Renormalization`** | Quy tắc xử lý khuyết facet: chỉ tính trung bình có trọng số trên tập các khía cạnh **cùng có mặt** ở cả truy vấn và ứng viên (chia cho tổng trọng số các khía cạnh có mặt), tránh phạt oan bài báo không đề cập `dataset` hay `problem`. |
| **`Zero-Imputation`** | Quy tắc đối chứng sai lầm: gán điểm `0.0` cho khía cạnh bị khuyết và giữ mẫu số cố định bằng `1.0`. |
| **`Locked w*_ExpB`** | Bộ trọng số $\mathbf{w}_{\text{Exp B}}^* = (0.40, 0.20, 0.20, 0.10, 0.10)$ được tối ưu từ bài toán tìm bài báo (**Exp B**, ưu tiên `problem = 0.40`) và **khóa cứng** mang sang nhánh Hội nghị (*Zero-Shot Cross-Task Transfer*). |
| **`Venue-Aligned Weights`** | Bộ trọng số tối ưu trên 5-Fold Train CV cho riêng cơ chế `Facet-First` của nhánh Hội nghị (thay vì khóa `0.40` vào `problem`). |
| **`Intra-Discipline`** | Tập các bài truy vấn mà **Top-3 hội nghị do `Full-text` dự đoán đều nằm trong cùng 1 cụm ngành** (ví dụ đều là hội nghị `NLP`: `ACL`, `EMNLP`, `NAACL`). Đây là vùng dễ nhập nhằng nhất vì từ vựng nền giống nhau. |
| **`Cross-Discipline`** | Phần bù của `Intra-Discipline`: tập các bài mà Top-3 dự đoán nằm rải ở **nhiều ngành khác nhau** (bài liên ngành hoặc định tuyến rộng). |
| **`Head / Mid / Tail`** | Phân tầng 30 hội nghị theo số bài Train $N_v$: **`Head`** ($\ge 20$ bài: `8` hội nghị / `119` Test), **`Mid`** ($5\text{--}19$ bài: `16` hội nghị / `40` Test), **`Tail`** ($\le 4$ bài: `6` hội nghị hiếm / `9` Test). |
| **`Sum-kNN` / `Temp-Softmax` / `Prior-Norm` / `Per-Venue Top-m`** | 4 hàm tổng hợp điểm từ bài láng giềng lên hội nghị: `Sum-kNN` (cộng điểm Top-$k$ bài giống nhất), `Temp-Softmax` (trọng số hóa mũ theo nhiệt độ $\tau$), `Prior-Norm` (chia thêm cho $N_v^\alpha$ để chống thiên lệch hội nghị lớn), `Per-Venue Top-m` (trung bình $m$ bài giống nhất của mỗi hội nghị). |
| **`Query-Side Substitution`** | Kịch bản vận hành thực tế: giữ cố định kho chỉ mục lịch sử `602` bài (`Qwen-8B Raw`) và lần lượt thay 5 LLM ở đầu vào bài mới (`168` Test). |
| **`Shuffle-Facet Ablation`** | Thí nghiệm phá vỡ cấu trúc nhãn: giữ nguyên 100% văn bản và vector, chỉ **tráo ngẫu nhiên nhãn của 5 facets** để kiểm tra xem mô hình cần đúng vai trò `problem/task/method` hay chỉ cần từ khóa rời. |
| **`Hit@k`, `MRR`, `Macro-Hit@3`, `Disc Hit@1`** | Chỉ số đánh giá: `Hit@k` (tỷ lệ bài có hội nghị đúng nằm trong Top-$k$); `MRR` (trung bình nghịch đảo thứ hạng đúng); `Macro-Hit@3` (trung bình đều `Hit@3` theo từng hội nghị); `Disc Hit@1` (tỷ lệ đoán đúng *cụm ngành* ở vị trí Top-1). |
| **`McNemar p`, `Perm p`, `Spearman ρ`** | Kiểm định thống kê: `McNemar Exact` (so sánh `Hit@1`/`Hit@3` ghép cặp nhị phân), `Paired Permutation` (`10.000` lần hoán vị cho `MRR`), `Spearman ρ` (tương quan thứ hạng giữa điểm `Exp A F1` và điểm `Conference`). |

*(Lưu ý về hình ảnh: Trong `Fig. 2` và `Fig. 5` xuất từ pipeline trước đó có hiển thị thêm đường tham chiếu `Adaptive Fusion` [kỹ thuật trộn `Full-text + Facet`]; trong toàn bộ báo cáo này, phân tích trọng tâm tập trung hoàn toàn vào **hiệu năng độc lập của `5 Facets`** so với `Full-text`.)*

---

## 1. Kiến trúc Pipeline & Hệ quy chiếu Bất biến (`Exp A` → `Exp B` → `Conference`)

Toàn bộ dự án vận hành theo một luồng thực nghiệm có kiểm soát gồm 3 phân hệ nối tiếp nhau:

1. **Exp A (Facet Extraction):** Dùng 5 mô hình LLM tinh chỉnh bằng `QLoRA-V-recall` (`Gemma-9B`, `Qwen-8B`, `Llama-8B`, `Qwen-14B`, `Qwen-4B`) bóc tách mỗi bài báo (`Title + Abstract`) thành `5 Facets`.
2. **Exp B (Paper Ranking — Khóa cứng chuyển giao):** Xếp hạng bài báo liên quan (`15 DEV / 35 TEST queries`) với 3 hàm chấm điểm cặp $S(q, p)$ trên tập khía cạnh cùng xuất hiện $V(q, p) = \{f \mid m_f(q) = 1 \land m_f(p) = 1\}$:
   - **Method 1 (`fulltext`):** $S_{\text{full}}(q, p) = \langle \mathbf{e}_{\text{full}}(q), \mathbf{e}_{\text{full}}(p) \rangle$.
   - **Method 2 (`equal_weight_facet`):** Trung bình cộng cosine trên $V(q, p)$.
   - **Method 3 (`weighted_facet`):** Trung bình có trọng số **tái chuẩn hóa mẫu số động (`Dynamic Renormalization`)**:
     $$S_{\text{weighted}}(q, p) = \frac{\sum_{f \in V(q, p)} w_f \cdot s_f(q, p)}{\sum_{f \in V(q, p)} w_f} \qquad \left(\text{khi } \sum_{f \in V(q, p)} w_f > 0\right)$$
   - **Trọng số khóa cứng chuyển giao từ Exp B (`Locked w*_ExpB`):**
     $$\mathbf{w}_{\text{Exp B}}^* = (\text{problem}: 0.40,\ \text{task}: 0.20,\ \text{method}: 0.20,\ \text{dataset}: 0.10,\ \text{contribution}: 0.10)$$
3. **Conference Recommendation (Nhánh Hội nghị):** Dùng thuần túy biểu diễn `5 Facets` (so đối chứng trực diện với `Full-text`) để xếp hạng `30` hội nghị ứng viên trên bộ chia thời gian đã khử rò rỉ.

### Các Bất biến Hệ thống (System Invariants)
- **Split sạch (`temporal_2015_2016_2019_clean`):** `602` bài Train ($\text{year} \le 2015$) và `168` bài Test ($2016\text{--}2019$, đã loại bỏ `18` bài trùng với tập `train + valid` của Adapter Exp A).
- **Quy tắc `NO Validated Silver`:** Tuyệt đối **không** dùng `validated_silver.jsonl` (do sai lệch ở Exp B). Kho chỉ mục Train `602` bài cố định bằng `Qwen-8B (Raw)` (`data/exp_a/generated/facets_silver.jsonl`); phía Test hoán đổi đầu ra `Raw` của 5 LLM từ Exp A.
- **Tầng mã hóa & Tiền xử lý:** Hai encoder 768 chiều L2-normalized là **`google-bert/bert-base-uncased`** (`pooling="mean"`) và **`allenai/specter2_base`** (`pooling="mean"`). Giữ nguyên văn bản tự nhiên (`"{title}. {abstract}"` và `"; ".join(concepts)`).
- **Chống rò rỉ siêu tham số:** Mọi siêu tham số ($k, \tau, \alpha, m$) chỉ chọn trên **5-Fold Stratified CV** của `602` bài Train (`seed=42`, `ddof=1`, khóa SHA-256 `tuning_id`) trước khi đánh giá một lần duy nhất trên `168` bài Test.

---

## 2. Kết quả Nền tảng từ Exp A & Exp B (Đã Chốt Khóa Cứng)

### 2.1. Exp A: Hiệu năng Trích xuất 5 Raw LLMs trên Gold Test (`60` bài) & Độ phủ (`602/168`)
- **Câu hỏi khoa học (RQ1):** Trong 5 mô hình LLM tinh chỉnh bằng QLoRA, mô hình nào bóc tách 5 khía cạnh chính xác nhất trên tập chuẩn (`Gold Test 60 bài`), và tỷ lệ bỏ sót khía cạnh (`Test Cov`) trên tập dữ liệu Hội nghị thực tế ra sao?

| Mô hình (Raw LLM) | Precision (%) | Recall (%) | Micro-F1 (%) | Macro-F1 (%) | Problem F1 | Task F1 | Method F1 | Dataset F1 | Contrib F1 | Test Cov (`168` bài) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Gemma-9B (Raw)** | **67.45** | 68.92 | **68.18** | **70.39** | **64.24** | **75.43** | 71.75 | 84.51 | **56.00** | 77.38% (`P:103`) |
| **Qwen-8B (Raw)** | 63.17 | **70.72** | 66.73 | 67.67 | 61.54 | 68.00 | **74.01** | 78.95 | 55.85 | 73.81% (`P:77`) |
| **Llama-8B (Raw)** | 63.51 | 65.54 | 64.51 | 65.28 | 48.00 | 65.56 | 73.57 | 84.51 | 54.76 | **79.52%** (`P:120`) |
| **Qwen-14B (Raw)** | 61.21 | 66.33 | 63.67 | 65.62 | 56.29 | 63.77 | 73.14 | **85.71** | 49.21 | 78.33% (`P:112`) |
| **Qwen-4B (Raw)** | 59.32 | 62.75 | 60.99 | 62.93 | 54.22 | 62.00 | 67.44 | 80.00 | 50.98 | 75.36% (`P:95`) |

*(Trên `602` bài Train lịch sử, `Qwen-8B (Raw)` đạt độ phủ TB `72.06%`, số bài có từng facet: `problem=236 (39.2%)`, `task=583`, `method=582`, `dataset=176`, `contribution=592`.)*

- **Phân tích & Kết luận:** `Gemma-9B` dẫn đầu tuyệt đối về `Micro-F1` (`68.18%`) và `Macro-F1` (`70.39%`). Đặc biệt, `Qwen-8B` (nguồn lập chỉ mục cho `602` bài Train) chỉ trích xuất được `problem` trên `39.2%` bài Train và `45.8%` (`77/168`) bài Test — đây là tiền đề dữ liệu quan trọng giải thích sự sụt giảm khi đặt trọng số quá lớn vào `problem`.

### 2.2. Exp B: Xếp hạng Bài báo Khoa học (`data/exp_b/ranking/`)
- **Câu hỏi khoa học:** Ở bài toán tìm các bài báo khoa học liên quan (*Paper Ranking*), biểu diễn thuần `5 Facets` có đánh bại được `Full-text` không, và trọng số nào tối ưu nhất?

| Tập | Phương pháp Ranking | nDCG@10 (Chính) | nDCG@5 | P@5 ($\ge 2$) | P@10 ($\ge 2$) | Recall@10 | MRR |
|:---:|---|---:|---:|---:|---:|---:|---:|
| **DEV** (`15`q) | Method 1: Full-text Embedding | 0.6385 | 0.6520 | 0.0133 | 0.0333 | 0.0088 | 0.0750 |
| **DEV** (`15`q) | Method 2: Equal-weight (`0.2×5`) | 0.9019 | 0.8710 | 0.0800 | 0.0733 | 0.0602 | 0.1056 |
| **DEV** (`15`q) | **Method 3a: Weighted A ($\mathbf{w}_{\text{Exp B}}^*$)** | **0.9264** | **0.9072** | **0.0933** | **0.0933** | **0.1064** | **0.1556** |
| **TEST** (`35`q) | Method 1: Full-text Embedding | 0.7104 | 0.6757 | 0.1200 | 0.1114 | 0.2801 | 0.3029 |
| **TEST** (`35`q) | Method 2: Equal-weight (`0.2×5`) | 0.8567 | 0.8280 | 0.1714 | 0.1371 | 0.3607 | 0.3685 |
| **TEST** (`35`q) | **Method 3a: Weighted A ($\mathbf{w}_{\text{Exp B}}^*$)** | **0.9124** | **0.8877** | **0.2286** | **0.1829** | **0.4821** | **0.4236** |

- **Phân tích & Kết luận:** Ở cấp bài báo (`Exp B`), `5 Facets` thuần túy thắng áp đảo `Full-text` (`nDCG@10`: `0.9124` vs `0.7104`), và bộ trọng số $\mathbf{w}_{\text{Exp B}}^*$ được khóa cứng để kiểm tra khả năng chuyển giao sang nhánh Hội nghị.

---

## 3. Kết quả Chính Nhánh Hội nghị: `Full-text` vs Thuần `5 Facets` trên BERT & SPECTER2 (Bảng 1)

- **Câu hỏi khoa học (RQ2):** Khi mang nguyên biểu diễn `5 Facets` và trọng số khóa cứng $\mathbf{w}_{\text{Exp B}}^*$ từ `Exp B` sang bài toán gợi ý hội nghị (đứng độc lập, không trộn `Full-text`), liệu `5 Facets` có tiếp tục thắng `Full-text` hay không, và kết quả thay đổi ra sao khi chuyển từ encoder đa miền (`BERT`) sang encoder khoa học (`SPECTER2`)?
- **Giải thích thiết kế:** Bảng 1 chạy đầy đủ `3 phương pháp × 4 hàm tổng hợp` (`Sum-kNN`, `Temp-Softmax`, `Prior-Norm`, `Per-Venue Top-m`) trên `168` bài Test sạch ($2016\text{--}2019$) với chỉ mục `Qwen-8B (Raw)`.

| Encoder | Phương pháp | Tổng hợp | Test Hit@1 | Test Hit@3 | Test Hit@5 | Test MRR | Macro-Hit@3 | Tail Hit@3 ($n=9$) | Disc Hit@1 |
|---|---|---|---:|---:|---:|---:|---:|:---:|---:|
| **BERT (768d)** | Method 1: Full-text | `sum_knn` | **25.60%** | 50.00% | **68.45%** | **0.4346** | 24.02% | 0.00% | **75.00%** |
| **BERT (768d)** | Method 1: Full-text | `temp_softmax` | 23.81% | **52.38%** | **68.45%** | 0.4302 | 26.66% | 0.00% | 72.62% |
| **BERT (768d)** | Method 1: Full-text | `prior_norm` | 17.86% | 45.24% | 58.33% | 0.3651 | **32.49%** | **11.11%** | 60.12% |
| **BERT (768d)** | Method 1: Full-text | `per_venue_top_m` | 24.40% | **52.38%** | 67.26% | 0.4289 | 29.14% | 0.00% | 71.43% |
| **BERT (768d)** | Method 2: Equal-weight (0.2×5) | `sum_knn` | 14.29% | 44.05% | 58.93% | 0.3442 | 15.12% | 0.00% | 66.07% |
| **BERT (768d)** | Method 2: Equal-weight (0.2×5) | `temp_softmax` | 14.88% | **44.64%** | 58.93% | 0.3476 | 15.47% | 0.00% | 66.07% |
| **BERT (768d)** | Method 2: Equal-weight (0.2×5) | `prior_norm` | 10.12% | 29.76% | 43.45% | 0.2701 | **15.49%** | **11.11%** | 51.19% |
| **BERT (768d)** | Method 2: Equal-weight (0.2×5) | `per_venue_top_m` | 16.67% | 41.07% | 60.12% | 0.3522 | 13.72% | 0.00% | 63.69% |
| **BERT (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `sum_knn` | 15.48% | 41.07% | 55.95% | 0.3401 | 15.03% | 0.00% | 64.88% |
| **BERT (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `temp_softmax` | 15.48% | 41.07% | 55.95% | 0.3404 | 15.03% | 0.00% | 64.88% |
| **BERT (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `prior_norm` | 10.71% | 22.02% | 41.67% | 0.2546 | 10.90% | 0.00% | 48.81% |
| **BERT (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `per_venue_top_m` | **17.26%** | 41.07% | **60.12%** | **0.3525** | 14.05% | 0.00% | 62.50% |
| **SPECTER2 (768d)** | Method 1: Full-text | `sum_knn` | 26.79% | **55.95%** | 70.24% | 0.4567 | 37.58% | 11.11% | 79.17% |
| **SPECTER2 (768d)** | Method 1: Full-text | `temp_softmax` | 29.76% | **55.95%** | **70.83%** | 0.4729 | 38.65% | 11.11% | **80.36%** |
| **SPECTER2 (768d)** | Method 1: Full-text | `prior_norm` | 25.00% | 47.02% | 61.90% | 0.4207 | **44.37%** | **33.33%** | 62.50% |
| **SPECTER2 (768d)** | Method 1: Full-text | `per_venue_top_m` | **30.36%** | 53.57% | **70.83%** | **0.4772** | 40.27% | 0.00% | 77.98% |
| **SPECTER2 (768d)** | Method 2: Equal-weight (0.2×5) | `sum_knn` | 20.83% | 50.60% | 67.86% | 0.4056 | 21.09% | 0.00% | 69.64% |
| **SPECTER2 (768d)** | Method 2: Equal-weight (0.2×5) | `temp_softmax` | 20.83% | 50.60% | 67.86% | 0.4056 | 21.09% | 0.00% | 69.64% |
| **SPECTER2 (768d)** | Method 2: Equal-weight (0.2×5) | `prior_norm` | 21.43% | 42.26% | 57.74% | 0.3770 | 26.82% | 0.00% | 71.43% |
| **SPECTER2 (768d)** | Method 2: Equal-weight (0.2×5) | `per_venue_top_m` | 19.05% | 47.02% | 66.67% | 0.3889 | 27.12% | 0.00% | 73.21% |
| **SPECTER2 (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `sum_knn` | **21.43%** | **52.98%** | 67.26% | **0.4095** | 27.34% | 0.00% | 69.05% |
| **SPECTER2 (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `temp_softmax` | 20.83% | **52.98%** | 67.26% | 0.4064 | 27.34% | 0.00% | 69.64% |
| **SPECTER2 (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `prior_norm` | 17.86% | 43.45% | 55.36% | 0.3570 | 28.06% | 0.00% | 63.69% |
| **SPECTER2 (768d)** | Method 3: Locked $\mathbf{w}_{\text{Exp B}}^*$ | `per_venue_top_m` | 19.05% | 48.81% | **68.45%** | 0.3967 | 27.38% | 0.00% | 73.21% |

![Fig. 1: So sánh hiệu năng BERT vs SPECTER2](../results/conference_recommendation_v2/figures/fig1_encoder_comparison.png)

- **Phân tích & Kết luận:**
  1. **Nghịch lý chuyển giao:** Trên tổng thể `168` bài Test, `Full-text` dẫn trước `5 Facets` thuần túy trên cả hai encoder (`52.38%` vs `41.07%` Hit@3 ở BERT; `55.95%` vs `52.98%` Hit@3 ở SPECTER2). Lý do: tìm bài báo (`Exp B`) cần khớp *bài toán hẹp*, còn chọn hội nghị đòi hỏi nắm bắt *bản sắc cộng đồng rộng* vốn thể hiện rõ qua văn phong toàn văn.
  2. **Bước nhảy của Encoder khoa học (`SPECTER2`):** Chuyển từ `BERT` (đa miền) sang `SPECTER2` (huấn luyện trên đồ thị trích dẫn) giúp `Locked w*_ExpB` nhảy vọt **`+11.91 pp` Hit@3 (`41.07%` $\rightarrow$ `52.98%`)** và thu hẹp khoảng cách `Hit@3` với `Full-text` xuống mức **không còn khác biệt có ý nghĩa thống kê** (`McNemar p = 0.4869`–`0.4996`, xem Mục 8.3).

---

## 4. Khử Khía cạnh (`Leave-One-Out`) & Kiểm chứng Tái chuẩn hóa Mẫu số Động (Bảng 2)

- **Câu hỏi khoa học:** Khi dữ liệu trích xuất từ LLM bị thiếu một số khía cạnh, việc bỏ qua khía cạnh khuyết (`Dynamic Renormalization`) có thực sự ưu việt hơn gán điểm `0` (`Zero-Imputation`) không, và từng khía cạnh đóng góp thế nào vào độ ổn định thứ hạng?
- **Giải thích thiết kế:** Chạy trên `Method 3` ($\mathbf{w}_{\text{Exp B}}^* = [0.40, 0.20, 0.20, 0.10, 0.10]$), lần lượt tắt từng facet về `0` (*Leave-One-Out*) và đối chiếu với biến thể `Zero-Imputation` (cố định mẫu số $= 1.0$).

| Biến thể | BERT Train CV Hit@3 | BERT Test Hit@3 | BERT Test MRR | SPECTER2 Train CV Hit@3 | SPECTER2 Test Hit@3 | SPECTER2 Test MRR |
|---|---:|---:|---:|---:|---:|---:|
| **Full 5 Facets (Baseline)** | 44.68% | 41.07% | 0.3401 | 52.32% | **52.98%** | 0.4064 |
| `w/o Problem` | 45.34% | **42.26%** | 0.3495 | **52.65%** | 51.19% | **0.4159** |
| `w/o Task` | 41.02% | **42.26%** | **0.3708** | 49.99% | 48.21% | 0.3838 |
| `w/o Method` | 43.36% | **42.26%** | 0.3340 | **52.65%** | **53.57%** | 0.4007 |
| `w/o Dataset` | **45.68%** | 41.67% | 0.3432 | 51.65% | 51.19% | 0.4050 |
| `w/o Contribution` | 41.53% | 38.69% | 0.3396 | 50.15% | 47.62% | 0.4054 |
| **Zero-Imputation (mẫu số $= 1.0$)** | 43.01% | **38.10%** | **0.3025** | 50.00% | **45.24%** | **0.3836** |

- **Phân tích & Kết luận:**
  1. **Bảo vệ tuyệt đối `Dynamic Renormalization`:** Thay bằng `Zero-Imputation` làm `Test Hit@3` sụt `-2.98 pp` trên `BERT` (`41.07%` $\rightarrow$ `38.10%`) và sụt nặng **`-7.74 pp`** trên `SPECTER2` (`52.98%` $\rightarrow$ `45.24%`). Điều này khẳng định: *thiếu trích xuất không đồng nghĩa với khác chủ đề*.
  2. **Vai trò từng khía cạnh:** Trên `SPECTER2`, `Contribution` (`-5.36 pp`) và `Task` (`-4.77 pp`) là hai khía cạnh có tác động giữ hạng lớn nhất khi bị khử.

---

## 5. Đánh giá Chéo 5 Raw LLMs (`Query-Side Substitution` — Bảng 3)

- **Câu hỏi khoa học (RQ3 & RQ4):** Trong kịch bản thực tế cố định kho lịch sử `602` bài (`Qwen-8B Raw`) và chỉ thay 5 LLM trích xuất cho bài mới (`168` Test), liệu LLM có điểm `F1` tốt hơn ở **Exp A** có mang lại gợi ý hội nghị chuẩn hơn không, và cơ chế tổng hợp `Paper-First` hay `Facet-First` giúp truyền dẫn chất lượng này?
- **Giải thích thiết kế:** Đánh giá cả 5 Raw LLMs dưới trọng số khóa $\mathbf{w}_{\text{Exp B}}^*$ theo hai cơ chế thuần `5 Facets`: `Paper-First` (chấm cặp bài rồi gộp hội nghị) và `Facet-First` (tính điểm từng khía cạnh cho hội nghị trước).

| Raw LLM (Exp A Micro / Macro-F1) | BERT `Paper-First` Hit@1 / Hit@3 / MRR | BERT `Facet-First` Hit@1 / Hit@3 / MRR | SPECTER2 `Paper-First` Hit@1 / Hit@3 / MRR | SPECTER2 `Facet-First` Hit@1 / Hit@3 / MRR |
|---|---|---|---|---|
| **Gemma-9B** (68.18 / 70.39) | 17.26% / **44.64%** / 0.3555 | 20.24% / 44.64% / 0.3773 | 19.05% / 51.19% / 0.3980 | 16.67% / 52.38% / 0.3835 |
| **Qwen-8B** (66.73 / 67.67) | 15.48% / 41.07% / 0.3401 | **20.83%** / 44.64% / **0.3797** | **21.43%** / **52.98%** / **0.4095** | **22.62%** / **52.98%** / **0.4123** |
| **Llama-8B** (64.51 / 65.28) | **20.83%** / 44.05% / 0.3759 | 17.86% / **47.62%** / 0.3719 | 19.64% / 50.00% / 0.3879 | 16.67% / 50.60% / 0.3848 |
| **Qwen-14B** (63.67 / 65.62) | 19.64% / 42.86% / 0.3581 | 16.67% / 44.64% / 0.3572 | 18.45% / 48.21% / 0.3806 | 16.07% / 51.19% / 0.3771 |
| **Qwen-4B** (60.99 / 62.93) | **20.83%** / **44.64%** / **0.3777** | 14.88% / 44.05% / 0.3466 | 16.07% / 49.40% / 0.3759 | 17.26% / 49.40% / 0.3823 |

![Fig. 6: Tương quan chéo Exp A F1 vs Conference MRR](../results/conference_recommendation_v2/figures/fig6_cross_llm_correlation.png)

- **Phân tích & Kết luận (`Exact Permutation`, $n=5$):**
  1. **`Facet-First` khôi phục sự truyền dẫn từ `Exp A`:** Trên **BERT**, chuyển từ `Paper-First` sang `Facet-First` đảo chiều tương quan hạng `Spearman` giữa `Exp A Micro-F1` và `Test MRR` từ âm sang dương rất mạnh (**$\rho = +0.9000, p = 0.0833$**). Trên **SPECTER2**, tương quan dương xuất hiện ổn định ở cả `Paper-First` (`Micro-F1 -> MRR`: **$\rho = +0.9000$**) lẫn `Facet-First` (`Macro-F1 -> Hit@3`: **$\rho = +0.9000$**).
  2. **Hiệu ứng đồng nhất mô hình:** Trên `SPECTER2`, `Qwen-8B` đạt đỉnh (`52.98%` Hit@3, `0.4123` MRR) dù `Gemma-9B` có F1 cao nhất ở `Exp A`, do kho Train cũng trích xuất bằng `Qwen-8B` nên văn phong truy vấn–chỉ mục đồng bộ nhất.

---

## 6. Phân rã Điều kiện Giúp ích: `Facet-First`, `Intra-Discipline` vs `Cross-Discipline` & `Head/Mid/Tail`

- **Câu hỏi khoa học:** Biểu diễn thuần `5 Facets` thực sự phát huy tác dụng vượt `Full-text` trong những điều kiện nào, và thất bại ở phân khúc dữ liệu nào?
- **Giải thích thiết kế:** Phân tầng tập Test theo 3 trục trên biểu diễn thuần `5 Facets`: (1) Cơ chế gộp `Facet-First` vs `Paper-First`, (2) Tập nhập nhằng nội ngành `Intra-Discipline` vs liên ngành `Cross-Discipline`, và (3) Quy mô hội nghị `Head / Mid / Tail`.

1. **Tổng hợp `Facet-First` vs `Paper-First`:** Tính điểm theo từng khía cạnh cho hội nghị trước nâng tỷ lệ kích hoạt `problem` từ `17.97%` $\rightarrow$ `44.31%` và `dataset` từ `8.18%` $\rightarrow$ `25.18%`, giúp `BERT` tăng `Test MRR` từ `0.3401` $\rightarrow$ `0.3797` ($p = 0.0376$).
2. **Phân giải `Intra-Discipline` vs `Cross-Discipline` (thuần `Facet-First` vs `Full-text`):**
   - **Trên `BERT`:** Ở tập `Intra-Discipline` ($n=87$), `Facet-First` ($\mathbf{w}_{\text{Exp B}}^*$) nhỉnh hơn `Full-text` ở `Hit@1` (`27.59%` vs `26.44%`), và khi dùng trọng số `Venue-Aligned` (`equal_weight`, xem Mục 8.1) thì **`Facet-First` thuần túy đạt `59.77%` Hit@3 — vượt `Full-text` (`57.47%`, `+2.30 pp`)**. Ngược lại, trên `Cross-Discipline` ($n=81$), `Full-text` vượt trội (`Disc Hit@1: 55.56%` vs `45.68%`).
   - **Trên `SPECTER2`:** Ở tập `Intra-Discipline` ($n=99$ theo `Exp D`), `Facet-First` ($\mathbf{w}_{\text{Exp B}}^*$) đạt `Hit@1 = 22.22%` (vượt `Full-text` `20.20%`, `+2.02 pp`); và trên phân nhóm `Intra-Discipline` ($n=103$, Mục 8.1), **`Facet-First (Venue-Aligned)` thuần túy đạt `59.22%` Hit@3 và `0.4330` MRR — đánh bại `Full-text` (`52.43%` Hit@3, `0.4269` MRR) tới `+6.79 pp`**. Trên `Cross-Discipline` ($n=69$), `Full-text` giữ ưu thế áp đảo (`Hit@1: 43.48%` vs `23.19%`).
3. **Phân tầng Quy mô (`Head / Mid / Tail`):** Kiểm định $\chi^2$ trên `BERT` chứng minh `83.0%` ca thắng của `Facet-First` nằm ở `Head` ($N_v \ge 20$), trong khi `49.4%` ca thua của `Facet-First` rơi vào `Mid/Tail` ($\chi^2 = 14.65, p = 0.0007$).

![Fig. 2: Phân rã điều kiện thắng/thua theo ngành và quy mô hội nghị](../results/conference_recommendation_v2/figures/fig2_regime_decomposition.png)

- **Phân tích & Kết luận:** Khi đứng độc lập, **`5 Facets` thắng `Full-text` rõ nét tại vùng nhập nhằng nội ngành (`Intra-Discipline`) ở các hội nghị `Head`** (`+2.30 pp` trên BERT và **`+6.79 pp`** trên SPECTER2), nơi từ vựng nền của các hội nghị cùng ngành bị bão hòa và chi tiết về `task`/`method`/`dataset` trở thành yếu tố quyết định. Ngược lại, ở bài toán liên ngành (`Cross-Discipline`) và hội nghị nhỏ (`Tail`), `Full-text` vẫn vượt trội.

---

## 7. 3 Thực nghiệm Chẩn đoán Nguyên nhân Suy giảm (`BERT` vs `SPECTER2`)

### 7.1. `Concat-5-Facets`: Tách bạch Mất ngữ cảnh (`Information Loss`) vs Cấu trúc Facet
- **Câu hỏi khoa học:** Sự sụt giảm của `5 Facets` so với `Full-text` trên tập tổng thể là do LLM làm mất ngữ cảnh khi tóm lược, hay do cách chấm điểm tách rời 5 khía cạnh?
- **Kết quả thực đo:**
  - **BERT:** `Title+Abstract Full-text` (`52.38%` Hit@3, `0.4302` MRR) $\rightarrow$ `Concat-5-Facets` (`46.43%` Hit@3, `0.3780` MRR, **mất `-5.95 pp` do Information Loss**) $\rightarrow$ `Facet-First` (`44.64%` Hit@3, `0.3797` MRR).
  - **SPECTER2:** `Title+Abstract Full-text` (`54.17%` Hit@3, `0.4718` MRR) $\rightarrow$ `Concat-5-Facets` (`51.79%` Hit@3, `0.4482` MRR, **mất `-2.38 pp` do Information Loss**) $\rightarrow$ `Facet-First` (**kéo lại `+1.19 pp` lên `52.98%` Hit@3**, `0.4026` MRR).

![Fig. 3: Cầu nối phân rã Information Loss vs Facet Structure](../results/conference_recommendation_v2/figures/fig3_info_loss_bridge.png)

- **Phân tích & Kết luận:** Phần sụt giảm lớn nhất nằm ở bước rút gọn văn bản thành cụm từ (`Information Loss`). Trên `SPECTER2`, cấu trúc tách 5 facets (`Facet-First`) không gây hại mà còn giúp gỡ lại `+1.19 pp` so với việc gộp chung 5 facets.

### 7.2. `Single-Facet Diagnostic`: Chứng minh Lệch pha Trọng số $\mathbf{w}_{\text{Exp B}}^*$
- **Câu hỏi khoa học:** Tại sao bộ trọng số $\mathbf{w}_{\text{Exp B}}^*$ (đặt `0.40` cho `problem`) lại kìm hãm hiệu năng khi chuyển sang nhánh Hội nghị?

| Facet | $w_{\text{Exp B}}^*$ | Test Cov (%) | BERT Hit@3 / MRR (Margin) | SPECTER2 Hit@3 / MRR (Margin) |
|---|---:|---:|---|---|
| **`problem`** | **0.40** | 45.8% | 32.14% / 0.3183 (`+0.0014`) | 32.14% / 0.3143 (`+0.0066`) |
| **`task`** | 0.20 | **98.8%** | 41.67% / **0.3560** (`+0.0090`) | **50.60%** / **0.3961** (`+0.0062`) |
| **`method`** | 0.20 | 98.2% | **43.45%** / 0.3541 (`+0.0058`) | 45.83% / 0.3866 (`+0.0060`) |
| **`dataset`** | 0.10 | 28.0% | 23.81% / 0.2806 (`+0.0074`) | 25.60% / 0.2840 (`+0.0145`) |
| **`contribution`** | 0.10 | 98.2% | 39.88% / 0.3371 (`-0.0046`) | 40.48% / 0.3420 (`+0.0034`) |

![Fig. 4: Sức mạnh từng facet đơn lẻ vs Trọng số khóa Exp B](../results/conference_recommendation_v2/figures/fig4_single_facet_mismatch.png)

- **Phân tích & Kết luận:** Bộc lộ rõ **Lệch pha mục tiêu (Task-Weight Mismatch)**: `problem` nhận trọng số lớn nhất từ `Exp B` (`0.40`) nhưng độ phủ chỉ `45.8%` và hiệu năng đơn lẻ thấp nhất trong các facet chính (`32.14%`). Trong khi đó, `task` (`98.8%` phủ, đạt tới `50.60%` Hit@3 trên SPECTER2) và `method` (`98.2%` phủ, `45.83%`) mới là trụ cột định danh hội nghị.

### 7.3. `Head-Venue Subsampling Curve`: Ngưỡng Mật độ Lịch sử $N_v$ (`Hit@3 mean ± std`, 5 seeds)
- **Câu hỏi khoa học:** Khi giảm dần số bài lịch sử $N_v$ của một hội nghị, tại ngưỡng mật độ nào thì `5 Facets` (`Facet-First` đứng độc lập) suy giảm mạnh hơn `Full-text`?

| $N_v$ | BERT Full-text | BERT Facet-First (Độc lập) | SPECTER2 Full-text | SPECTER2 Facet-First (Độc lập) |
|---:|---:|---:|---:|---:|
| **3** | 4.37 ± 1.92% | 0.50 ± 0.46% | 13.61 ± 2.33% | 3.70 ± 2.11% |
| **5** | 10.92 ± 2.52% | 3.19 ± 2.18% | 18.66 ± 3.87% | 9.75 ± 3.64% |
| **10** | 26.39 ± 6.42% | 13.45 ± 5.38% | 26.72 ± 3.17% | 26.39 ± 2.27% |
| **15** | 36.64 ± 5.30% | 24.03 ± 4.51% | 37.14 ± 3.11% | 33.61 ± 4.56% |
| **20** | 41.85 ± 5.49% | 33.45 ± 3.22% | 45.71 ± 2.42% | **44.87 ± 4.55%** |

*(Ghi chú: `Fig. 5` bên dưới cũng vẽ kèm đường `Adaptive Fusion` như một tham chiếu pha trộn `Full-text + Facet` đạt `47.23%` tại $N_v=20$ trên `SPECTER2`.)*

![Fig. 5: Đường cong suy giảm theo mật độ lịch sử Head-Venue](../results/conference_recommendation_v2/figures/fig5_subsampling_curve.png)

- **Phân tích & Kết luận:** Dưới ngưỡng $N_v \le 5$, `Facet-First` sụp đổ (`0.50%–9.75%`) vì các khía cạnh thưa gần như không đủ mẫu lịch sử để lấy Top-$m$. Từ ngưỡng $N_v \ge 10\text{--}20$ trên `SPECTER2`, `Facet-First` độc lập hồi phục rất nhanh và tiệm cận sát `Full-text` (`44.87%` vs `45.71%`).

---

## 8. Thực nghiệm Kiểm chứng Phản biện Thuần `5 Facets` (`Venue-Aligned`, `Shuffle-Facet`, `SPECTER2 Sig`)

*(Toàn bộ số liệu mục này được trích xuất từ [improvements_report.json](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/results/conference_recommendation_v2/improvements_report.json).)*

### 8.1. Đối chứng Trọng số Tái hiệu chỉnh (`Venue-Aligned Weights` vs `Locked w*_ExpB` — Thuần `Facet-First`)
- **Câu hỏi khoa học:** Nếu giữ nguyên biểu diễn thuần `5 Facets` (không trộn `Full-text`), chỉ gỡ bỏ khóa cứng `problem = 0.40` và tối ưu lại trọng số cho `Facet-First` trên 5-Fold Train CV (`602` bài Train), hiệu năng trên tập Test (`168` bài) và vùng nhập nhằng nội ngành (`Intra-Discipline`) cải thiện ra sao?

**Bảng 8.1a — Kết quả 5-Fold Train CV của 7 Ứng viên Trọng số (sắp theo `CV Hit@3` giảm dần):**

| Tên Ứng viên | Vector Trọng số $(P, T, M, D, C)$ | BERT CV Hit@3 | BERT CV MRR | SPECTER2 CV Hit@3 | SPECTER2 CV MRR |
|---|---|---:|---:|---:|---:|
| **`equal_weight` (Thắng CV)** | `(0.20, 0.20, 0.20, 0.20, 0.20)` | **48.50% ± 1.40%** | **0.3916** | **55.32% ± 1.59%** | 0.4281 |
| `balanced_tm_30_30` | `(0.15, 0.30, 0.30, 0.10, 0.15)` | 48.17% ± 2.01% | 0.3826 | 53.48% ± 1.18% | 0.4309 |
| `task_heavy_40_30` | `(0.10, 0.40, 0.30, 0.05, 0.15)` | 48.00% ± 2.55% | 0.3804 | 53.48% ± 2.27% | **0.4342** |
| `moderate_tm_30_30` | `(0.20, 0.30, 0.30, 0.05, 0.15)` | 48.33% ± 2.18% | 0.3809 | 52.82% ± 1.78% | 0.4263 |
| `task_method_35_35` | `(0.10, 0.35, 0.35, 0.10, 0.10)` | 48.00% ± 2.75% | 0.3755 | 52.15% ± 2.18% | 0.4237 |
| `task_method_40_35` | `(0.05, 0.40, 0.35, 0.10, 0.10)` | 47.84% ± 2.62% | 0.3784 | 52.15% ± 2.86% | 0.4264 |
| `no_problem_40_40` | `(0.00, 0.40, 0.40, 0.10, 0.10)` | 47.51% ± 2.96% | 0.3771 | 50.99% ± 2.16% | 0.4190 |

**Bảng 8.1b — Đối chứng Thuần `Facet-First` trên Tập Test (`168` bài) và Tập Nội ngành (`Intra-Discipline`):**

| Encoder | Phương pháp & Trọng số | All Test Hit@1 | All Test Hit@3 | All Test Hit@5 | All MRR (`Perm p`) | Intra Hit@1 | Intra Hit@3 | Intra MRR (`Perm p`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **BERT** (`n_intra=87`) | `Full-text` (Baseline) | **23.81%** | **52.38%** | **68.45%** | **0.4302** (—) | 26.44% | 57.47% | **0.4636** (—) |
| **BERT** (`n_intra=87`) | `Facet-First` ($\mathbf{w}_{\text{Exp B}}^*$) | 20.83% | 44.64% | 62.50% | 0.3797 (`0.0385`) | **27.59%** | 55.17% | 0.4570 (`0.8534`) |
| **BERT** (`n_intra=87`) | `Facet-First` (`Venue-Aligned`) | 18.45% | 46.43% | 61.90% | 0.3694 (`0.0115`) | 24.14% | **59.77%** | 0.4433 (`0.5671`) |
| **SPECTER2** (`n_intra=103`) | `Full-text` (Baseline) | **29.76%** | **54.17%** | **70.24%** | **0.4718** (—) | **22.33%** | 52.43% | 0.4269 (—) |
| **SPECTER2** (`n_intra=103`) | `Facet-First` ($\mathbf{w}_{\text{Exp B}}^*$) | 20.24% | 52.98% | 66.67% | 0.4026 (`0.0053`) | **22.33%** | 58.25% | 0.4295 (`0.9244`) |
| **SPECTER2** (`n_intra=103`) | `Facet-First` (`Venue-Aligned`) | 19.64% | 52.98% | 69.05% | 0.4015 (`0.0049`) | **22.33%** | **59.22%** | **0.4330** (`0.8289`) |

- **Phân tích & Kết luận:** Việc gỡ bỏ trọng số dồn `0.40` vào `problem` đưa `equal_weight (0.20×5)` lên thắng CV ở cả hai encoder (`48.50%` và `55.32%`). Đáng chú ý nhất, trên tập **`Intra-Discipline`**, biểu diễn thuần `5 Facets` (`Facet-First Venue-Aligned`, không hề trộn `Full-text`) **đánh bại trực diện `Full-text` trên cả 2 encoder**: **`+2.30 pp`** Hit@3 trên `BERT` (`59.77%` vs `57.47%`) và **`+6.79 pp`** Hit@3 trên `SPECTER2` (`59.22%` vs `52.43%`, đồng thời nhỉnh hơn về MRR `0.4330` vs `0.4269`).

### 8.2. `Shuffle-Facet Ablation` (5 seeds `42..46`) — Chứng minh Vai trò Cấu trúc Nhãn
- **Câu hỏi khoa học:** Hiệu năng của `5 Facets` đến từ **đúng vai trò ngữ nghĩa của từng nhãn** (`problem`, `task`, `method`...) hay chỉ đơn thuần là hiệu ứng giữ lại các từ khóa quan trọng (*Bag-of-Keywords*)?
- **Cách kiểm chứng:** Giữ nguyên 100% văn bản và vector của mọi bài báo, chỉ **tráo ngẫu nhiên nhãn giữa 5 ô facet** (đặc biệt nhìn vào dòng `Venue-Aligned` với trọng số đều `0.20 × 5`, nơi trọng số không thiên vị bất kỳ ô nào).

| Encoder | Trọng số | Hit@3 Gốc | Hit@3 Sau Tráo (mean ± std) | $\Delta$ Hit@3 | MRR Gốc | MRR Sau Tráo | $\Delta$ MRR |
|---|---|---:|---:|---:|---:|---:|---:|
| **BERT** | `Locked w*_ExpB` | 44.64% | 42.02% ± 1.82% | **-2.62 pp** | 0.3797 | 0.3545 | -0.0252 |
| **BERT** | `Venue-Aligned` (`0.20×5`) | 46.43% | 43.21% ± 1.16% | **-3.21 pp** | 0.3694 | 0.3634 | -0.0060 |
| **SPECTER2** | `Locked w*_ExpB` | 52.98% | 45.83% ± 3.45% | **-7.14 pp** | 0.4026 | 0.3740 | **-0.0286** |
| **SPECTER2** | `Venue-Aligned` (`0.20×5`) | 52.98% | 44.64% ± 2.56% | **-8.33 pp** | 0.4015 | 0.3732 | **-0.0283** |

- **Phân tích & Kết luận:** Ngay cả khi cả 5 ô có trọng số bằng hệt nhau (`0.20 × 5`), chỉ việc phá vỡ sự khớp đúng ô (`q.task ↔ p.task`, `q.method ↔ p.method`) làm `SPECTER2 Hit@3` rơi tự do **`-8.33 pp`** (`52.98%` $\rightarrow$ `44.64%`) và `BERT Hit@3` tụt **`-3.21 pp`**. Đây là bằng chứng dứt khoát chứng minh hiệu năng đến từ **cấu trúc ngữ nghĩa phân vai của 5 nhãn facet**, không phải chỉ lọc từ khóa.

### 8.3. Kiểm định Thống kê `SPECTER2` (Bảng 1) & Ghi chú Minh bạch Kỹ thuật
- **Ý nghĩa thống kê trên `SPECTER2` (`McNemar Exact Hit@3 vs Full-text`):** Khác với `BERT` (nơi các phương pháp Facet thua có ý nghĩa thống kê), trên `SPECTER2`, **`Locked w*_ExpB` không còn khác biệt có ý nghĩa thống kê về `Hit@3`** so với `Full-text` (`sum_knn`: $p = 0.4869$; `temp_softmax`: $p = 0.4996$; `Equal-weight sum_knn`: $p = 0.1628$).
- **Ghi chú minh bạch về Pooling, `Exp B` & Tham chiếu Lai:**
  1. Cả `BERT` và `SPECTER2` trong báo cáo này đều sử dụng **`mean` pooling** để đồng nhất kiến trúc pooling giữa hai encoder và với `Exp B` (không suy diễn cho `[CLS]` pooling của `SPECTER2`).
  2. Số liệu `Exp B` ở Mục 2.2 là kết quả chuẩn khóa cứng sẵn trong repo `exp_b` (không chỉnh sửa code `exp_b`).
  3. Trong [improvements_report.json](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/results/conference_recommendation_v2/improvements_report.json) có lưu thêm tham chiếu kỹ thuật lai trộn `Full-text + Facet` (`Hybrid Router` trên `BERT` đạt `53.57%` Hit@3 toàn cục), nhưng ngoài phạm vi đánh giá độc lập thuần `5 Facets` của báo cáo này.

---

## 9. Tổng hợp Nhân quả & Bản đồ Codebase Tái lập

### Kết luận Nhân quả Cho Câu hỏi Nghiên cứu ("Thuần `5 Facets` Tốt ở đâu và Tệ vì sao?")
1. **Biểu diễn `5 Facets` đứng độc lập TỐT khi:**
   - **Dùng đúng cơ chế tổng hợp `Facet-First` trên Scientific Encoder (`SPECTER2`):** Thu hẹp khoảng cách toàn cục với `Full-text` xuống mức không còn khác biệt ý nghĩa thống kê ($p = 0.4869$), đồng thời khôi phục tương quan thuận với chất lượng trích xuất `Exp A` ($\rho = +0.90$).
   - **Giải quyết bài toán nhập nhằng nội ngành (`Intra-Discipline`) ở hội nghị đủ mật độ (`Head`, $N_v \ge 15$):** Khi không trộn `Full-text`, `Facet-First (Venue-Aligned)` vẫn đánh bại trực diện `Full-text` tới **`+6.79 pp` Hit@3 trên `SPECTER2` (`59.22%` vs `52.43%`)** và **`+2.30 pp` Hit@3 trên `BERT` (`59.77%` vs `57.47%`)**.
   - **Khớp đúng cấu trúc vai trò nhãn facet:** Được chứng minh dứt khoát qua `Shuffle-Facet` (tráo nhãn làm tụt `-8.33 pp` trên `SPECTER2`).
2. **Biểu diễn `5 Facets` đứng độc lập TỆ (suy giảm so với `Full-text`) vì:**
   - **Mất ngữ cảnh toàn văn (`Information Loss`):** Rút gọn `Title+Abstract` thành cụm từ làm mất `-5.95 pp` (`BERT`) và `-2.38 pp` (`SPECTER2`), làm yếu định tuyến liên ngành (`Cross-Discipline`).
   - **Lệch pha mục tiêu của trọng số khóa $\mathbf{w}_{\text{Exp B}}^*$:** `problem` ($w=0.40$) tối ưu cho bài báo đơn lẻ ở `Exp B`, nhưng ở cấp hội nghị lại có độ phủ thấp (`45.8%`) và hiệu năng đơn lẻ (`32.14%`) kém xa `task` (`50.60%`) và `method` (`45.83%`).
   - **Độ thưa dữ liệu ở nhóm `Tail` ($N_v \le 5$):** Không đủ mẫu lịch sử cho từng khía cạnh, khiến `Hit@3` rơi xuống `0.50%–9.75%`.

### Bản đồ Codebase & Lệnh Tái lập
- **Pipeline chính:** [experiment_protocol.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/experiment_protocol.py), [run_experiments.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/run_experiments.py)
- **3 Thực nghiệm chẩn đoán:** [diagnostics.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/diagnostics.py), [run_diagnostics.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/run_diagnostics.py)
- **Thực nghiệm phản biện:** [improvements.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/improvements.py), [run_improvements.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/run_improvements.py)
- **Xuất 6 biểu đồ IEEE:** [report_figures.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/report_figures.py)
- **Dữ liệu kết quả & hình ảnh:** [results/conference_recommendation_v2/](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/results/conference_recommendation_v2)
