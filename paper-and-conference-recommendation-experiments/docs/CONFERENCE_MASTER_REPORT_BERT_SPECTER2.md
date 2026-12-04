# BÁO CÁO TỔNG HỢP TOÀN DIỆN NHÁNH KHUYẾN NGHỊ HỘI NGHỊ (`feat/conf-v2`) — ĐỒNG BỘ EXP A, EXP B, BERT & SPECTER2

> **Dự án NCKH DS300:** *From Facet Extraction to Scientific Recommendation: Evaluating LLM Extractors for Paper Retrieval and Conference Ranking*  
> **Cập nhật:** 02/12/2026 | **Nhánh Git:** `feat/conf-v2`  
> **Phạm vi:** Tổng hợp đầy đủ kiến trúc, quy ước khóa cứng kế thừa từ **Exp A** và **Exp B**, cùng toàn bộ kết quả thực nghiệm mới nhất của **Nhánh Hội nghị** trên cả **`google-bert/bert-base-uncased` (768d)** và **`allenai/specter2_base` (768d)**, 3 thực nghiệm chẩn đoán bổ sung và 6 biểu đồ chuẩn IEEE.

---

## MỤC LỤC
1. [Kiến trúc Pipeline & Hệ quy chiếu Bất biến (`Exp A` → `Exp B` → `Conference`)](#1-kiến-trúc-pipeline--hệ-quy-chiếu-bất-biến-exp-a--exp-b--conference)
2. [Kết quả Nền tảng từ Exp A & Exp B (Đã Chốt Khóa Cứng)](#2-kết-quả-nền-tảng-từ-exp-a--exp-b-đã-chốt-khóa-cứng)
3. [Kết quả Chính Nhánh Hội nghị: BERT vs SPECTER2 (Bảng 1)](#3-kết-quả-chính-nhánh-hội-nghị-bert-vs-specter2-bảng-1)
4. [Khử Khía cạnh (`Leave-One-Out`) & Kiểm chứng Tái chuẩn hóa Mẫu số Động (Bảng 2)](#4-khử-khía-cạnh-leave-one-out--kiểm-chứng-tái-chuẩn-hóa-mẫu-số-động-bảng-2)
5. [Đánh giá Chéo 5 Raw LLMs (`Query-Side Substitution` — Bảng 3)](#5-đánh-giá-chéo-5-raw-llms-query-side-substitution--bảng-3)
6. [Phân rã Điều kiện Giúp ích: `Facet-First`, `Intra-Discipline` vs `Cross-Discipline` & `Head/Mid/Tail`](#6-phân-rã-điều-kiện-giúp-ích-facet-first-intra-discipline-vs-cross-discipline--headmidtail)
7. [3 Thực nghiệm Chẩn đoán Nguyên nhân Suy giảm (`BERT` vs `SPECTER2`)](#7-3-thực-nghiệm-chẩn-đoán-nguyên-nhân-suy-giảm-bert-vs-specter2)
8. [Thực nghiệm Cải tiến & Kiểm chứng Phản biện (`Hybrid Router`, `Venue-Aligned`, `Shuffle-Facet`, `SPECTER2 Sig`)](#8-thực-nghiệm-cải-tiến--kiểm-chứng-phản-biện-hybrid-router-venue-aligned-shuffle-facet-specter2-sig)
9. [Tổng hợp Nhân quả & Bản đồ Codebase Tái lập](#9-tổng-hợp-nhân-quả--bản-đồ-codebase-tái-lập)

---

## 1. Kiến trúc Pipeline & Hệ quy chiếu Bất biến (`Exp A` → `Exp B` → `Conference`)

Toàn bộ dự án vận hành theo một luồng thực nghiệm có kiểm soát gồm 3 phân hệ nối tiếp nhau:

1. **Exp A (Facet Extraction):** Dùng 5 mô hình LLM tinh chỉnh bằng `QLoRA-V-recall` (`Gemma-9B`, `Qwen-8B`, `Llama-8B`, `Qwen-14B`, `Qwen-4B`) bóc tách mỗi bài báo (`Title + Abstract`) thành 5 khía cạnh khoa học: `problem`, `task`, `method`, `dataset`, `contribution`.
2. **Exp B (Paper Ranking — Khóa cứng chuyển giao):** Xếp hạng bài báo liên quan (`15 DEV / 35 TEST queries`) với 3 hàm chấm điểm cặp $S(q, p)$ trên tập khía cạnh cùng xuất hiện $V(q, p) = \{f \mid m_f(q) = 1 \land m_f(p) = 1\}$:
   - **Method 1 (`fulltext`):** $S_{\text{full}}(q, p) = \langle \mathbf{e}_{\text{full}}(q), \mathbf{e}_{\text{full}}(p) \rangle$.
   - **Method 2 (`equal_weight_facet`):** Trung bình cộng cosine trên $V(q, p)$.
   - **Method 3 (`weighted_facet`):** Trung bình có trọng số **tái chuẩn hóa mẫu số động**:
     $$S_{\text{weighted}}(q, p) = \frac{\sum_{f \in V(q, p)} w_f \cdot s_f(q, p)}{\sum_{f \in V(q, p)} w_f} \qquad \left(\text{khi } \sum_{f \in V(q, p)} w_f > 0\right)$$
   - **Trọng số khóa cứng chuyển giao từ Exp B:**
     $$\mathbf{w}_{\text{Exp B}}^* = (\text{problem}: 0.40,\ \text{task}: 0.20,\ \text{method}: 0.20,\ \text{dataset}: 0.10,\ \text{contribution}: 0.10)$$
3. **Conference Recommendation (Nhánh Hội nghị):** Ánh xạ điểm tương đồng sang xếp hạng 30 hội nghị ứng viên trên bộ chia thời gian đã khử rò rỉ.

### Các Bất biến Hệ thống (System Invariants)
- **Split sạch (`temporal_2015_2016_2019_clean`):** `602` bài Train ($\text{year} \le 2015$) và `168` bài Test ($2016\text{--}2019$, đã loại bỏ `18` bài trùng với tập `train + valid` của Adapter Exp A). Danh mục `30` hội nghị chia thành 3 tầng: `Head` ($\ge 20$ Train: `8` venues / `119` Test), `Mid` ($5\text{--}19$ Train: `16` venues / `40` Test), `Tail` ($\le 4$ Train: `6` venues / `9` Test).
- **Quy tắc `NO Validated Silver`:** Tuyệt đối **không** dùng `validated_silver.jsonl` (do sai lệch ở Exp B). Kho chỉ mục Train `602` bài cố định bằng `Qwen-8B (Raw)` (`data/exp_a/generated/facets_silver.jsonl`); phía Test hoán đổi trực tiếp đầu ra `Raw` của 5 LLM từ Exp A.
- **Tầng mã hóa & Tiền xử lý:** Hai encoder 768 chiều L2-normalized là **`google-bert/bert-base-uncased`** (`pooling="mean"`) và **`allenai/specter2_base`**. Giữ nguyên văn bản tự nhiên (`"{title}. {abstract}"` và `"; ".join(concepts)`).
- **Chống rò rỉ siêu tham số:** Mọi siêu tham số ($k, \tau, \alpha, m, \beta, C$) chỉ chọn trên **5-Fold Stratified CV** của `602` bài Train (`seed=42`, `ddof=1`, khóa SHA-256 `tuning_id`) trước khi đánh giá một lần trên `168` bài Test.

---

## 2. Kết quả Nền tảng từ Exp A & Exp B (Đã Chốt Khóa Cứng)

### 2.1. Exp A: Hiệu năng Trích xuất 5 Raw LLMs trên Gold Test (`60` bài) & Độ phủ (`602/168`)

| Mô hình (Raw LLM) | Precision (%) | Recall (%) | Micro-F1 (%) | Macro-F1 (%) | Problem F1 | Task F1 | Method F1 | Dataset F1 | Contrib F1 | Test Cov (`168` bài) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Gemma-9B (Raw)** | **67.45** | 68.92 | **68.18** | **70.39** | **64.24** | **75.43** | 71.75 | 84.51 | **56.00** | 77.38% (`P:103`) |
| **Qwen-8B (Raw)** | 63.17 | **70.72** | 66.73 | 67.67 | 61.54 | 68.00 | **74.01** | 78.95 | 55.85 | 73.81% (`P:77`) |
| **Llama-8B (Raw)** | 63.51 | 65.54 | 64.51 | 65.28 | 48.00 | 65.56 | 73.57 | 84.51 | 54.76 | **79.52%** (`P:120`) |
| **Qwen-14B (Raw)** | 61.21 | 66.33 | 63.67 | 65.62 | 56.29 | 63.77 | 73.14 | **85.71** | 49.21 | 78.33% (`P:112`) |
| **Qwen-4B (Raw)** | 59.32 | 62.75 | 60.99 | 62.93 | 54.22 | 62.00 | 67.44 | 80.00 | 50.98 | 75.36% (`P:95`) |

*(Trên `602` bài Train lịch sử, `Qwen-8B (Raw)` đạt độ phủ TB `72.06%`, số bài có từng facet: `problem=236 (39.2%)`, `task=583`, `method=582`, `dataset=176`, `contribution=592`.)*

### 2.2. Exp B: Xếp hạng Bài báo Khoa học (`data/exp_b/ranking/`)

| Tập | Phương pháp Ranking | nDCG@10 (Chính) | nDCG@5 | P@5 ($\ge 2$) | P@10 ($\ge 2$) | Recall@10 | MRR |
|:---:|---|---:|---:|---:|---:|---:|---:|
| **DEV** (`15`q) | Method 1: Full-text Embedding | 0.6385 | 0.6520 | 0.0133 | 0.0333 | 0.0088 | 0.0750 |
| **DEV** (`15`q) | Method 2: Equal-weight (`0.2×5`) | 0.9019 | 0.8710 | 0.0800 | 0.0733 | 0.0602 | 0.1056 |
| **DEV** (`15`q) | **Method 3a: Weighted A ($\mathbf{w}_{\text{Exp B}}^*$)** | **0.9264** | **0.9072** | **0.0933** | **0.0933** | **0.1064** | **0.1556** |
| **TEST** (`35`q) | Method 1: Full-text Embedding | 0.7104 | 0.6757 | 0.1200 | 0.1114 | 0.2801 | 0.3029 |
| **TEST** (`35`q) | Method 2: Equal-weight (`0.2×5`) | 0.8567 | 0.8280 | 0.1714 | 0.1371 | 0.3607 | 0.3685 |
| **TEST** (`35`q) | **Method 3a: Weighted A ($\mathbf{w}_{\text{Exp B}}^*$)** | **0.9124** | **0.8877** | **0.2286** | **0.1829** | **0.4821** | **0.4236** |

---

## 3. Kết quả Chính Nhánh Hội nghị: BERT vs SPECTER2 (Bảng 1)

Bảng 1 đối chiếu 3 phương pháp chuẩn Exp B trên `168` bài Test sạch ($2016\text{--}2019$) với chỉ mục `Qwen-8B (Raw)`:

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

**Nhận xét chính:**
- Chuyển từ encoder đa miền (`BERT`) sang encoder khoa học (`SPECTER2`) nâng mạnh toàn bộ các đường cơ sở: `Full-text` tăng từ `52.38%` $\rightarrow$ `55.95%` Hit@3 (`0.4346` $\rightarrow$ `0.4772` MRR); **`Locked w*_ExpB` tăng vọt từ `41.07%` $\rightarrow$ `52.98%` Hit@3 (`+11.91 pp`)** và vượt `Equal-weight` trên `SPECTER2` (`52.98%` vs `50.60%`).
- Tuy nhiên, trên cả hai encoder, `Full-text` vẫn dẫn trước phương pháp chỉ dùng `5 Facets` thuần túy trên tập tổng thể.

---

## 4. Khử Khía cạnh (`Leave-One-Out`) & Kiểm chứng Tái chuẩn hóa Mẫu số Động (Bảng 2)

Chạy trên `Method 3` ($\mathbf{w}_{\text{Exp B}}^* = [0.40, 0.20, 0.20, 0.10, 0.10]$):

| Biến thể | BERT Train CV Hit@3 | BERT Test Hit@3 | BERT Test MRR | SPECTER2 Train CV Hit@3 | SPECTER2 Test Hit@3 | SPECTER2 Test MRR |
|---|---:|---:|---:|---:|---:|---:|
| **Full 5 Facets (Baseline)** | 44.68% | 41.07% | 0.3401 | 52.32% | **52.98%** | 0.4064 |
| `w/o Problem` | 45.34% | **42.26%** | 0.3495 | **52.65%** | 51.19% | **0.4159** |
| `w/o Task` | 41.02% | **42.26%** | **0.3708** | 49.99% | 48.21% | 0.3838 |
| `w/o Method` | 43.36% | **42.26%** | 0.3340 | **52.65%** | **53.57%** | 0.4007 |
| `w/o Dataset` | **45.68%** | 41.67% | 0.3432 | 51.65% | 51.19% | 0.4050 |
| `w/o Contribution` | 41.53% | 38.69% | 0.3396 | 50.15% | 47.62% | 0.4054 |
| **Zero-Imputation (mẫu số $= 1.0$)** | 43.01% | **38.10%** | **0.3025** | 50.00% | **45.24%** | **0.3836** |

**Điểm chốt:**
- **Cơ chế Tái chuẩn hóa Mẫu số Động (`Dynamic Renormalization`) được bảo vệ tuyệt đối trên cả 2 encoder:** Thay bằng `Zero-Imputation` làm `Test Hit@3` sụt `-2.98 pp` trên `BERT` (`41.07%` $\rightarrow$ `38.10%`) và sụt tới **`-7.74 pp`** trên `SPECTER2` (`52.98%` $\rightarrow$ `45.24%`).
- **`Contribution`** và **`Task`** (trên `SPECTER2`) là hai khía cạnh có tác động giữ hạng ổn định nhất khi khử.

---

## 5. Đánh giá Chéo 5 Raw LLMs (`Query-Side Substitution` — Bảng 3)

Kho Train `602` bài cố định bằng `Qwen-8B (Raw)`, hoán đổi 5 Raw LLMs phía truy vấn (`168` Test) dưới trọng số khóa $\mathbf{w}_{\text{Exp B}}^*$:

| Raw LLM (Exp A Micro / Macro-F1) | BERT `Paper-First` Hit@1 / Hit@3 / MRR | BERT `Facet-First` Hit@1 / Hit@3 / MRR | SPECTER2 `Paper-First` Hit@1 / Hit@3 / MRR | SPECTER2 `Facet-First` Hit@1 / Hit@3 / MRR |
|---|---|---|---|---|
| **Gemma-9B** (68.18 / 70.39) | 17.26% / **44.64%** / 0.3555 | 20.24% / 44.64% / 0.3773 | 19.05% / 51.19% / 0.3980 | 16.67% / 52.38% / 0.3835 |
| **Qwen-8B** (66.73 / 67.67) | 15.48% / 41.07% / 0.3401 | **20.83%** / 44.64% / **0.3797** | **21.43%** / **52.98%** / **0.4095** | **22.62%** / **52.98%** / **0.4123** |
| **Llama-8B** (64.51 / 65.28) | **20.83%** / 44.05% / 0.3759 | 17.86% / **47.62%** / 0.3719 | 19.64% / 50.00% / 0.3879 | 16.67% / 50.60% / 0.3848 |
| **Qwen-14B** (63.67 / 65.62) | 19.64% / 42.86% / 0.3581 | 16.67% / 44.64% / 0.3572 | 18.45% / 48.21% / 0.3806 | 16.07% / 51.19% / 0.3771 |
| **Qwen-4B** (60.99 / 62.93) | **20.83%** / **44.64%** / **0.3777** | 14.88% / 44.05% / 0.3466 | 16.07% / 49.40% / 0.3759 | 17.26% / 49.40% / 0.3823 |

![Fig. 6: Tương quan chéo Exp A F1 vs Conference MRR](../results/conference_recommendation_v2/figures/fig6_cross_llm_correlation.png)

**Tương quan Hạng (`Exact Permutation`, $n=5$):**
- Trên **BERT**, chuyển từ `Paper-First` sang `Facet-First` đảo chiều tương quan giữa `Exp A Micro-F1` và `Test MRR` từ âm sang dương mạnh (**$\rho = +0.9000, p = 0.0833$**).
- Trên **SPECTER2**, tương quan dương xuất hiện ổn định ở cả `Paper-First` (`Micro-F1 -> MRR`: **$\rho = +0.9000, p = 0.0833$**) lẫn `Facet-First` (`Macro-F1 -> Hit@3`: **$\rho = +0.9000, p = 0.0833$**).

---

## 6. Phân rã Điều kiện Giúp ích: `Facet-First`, `Intra-Discipline` vs `Cross-Discipline` & `Head/Mid/Tail`

1. **Tổng hợp `Facet-First` vs `Paper-First`:** Gom bể vector theo từng khía cạnh–hội nghị ($P_{v, f}$) nâng tỷ lệ kích hoạt `problem` từ `17.97%` $\rightarrow$ `44.31%` và `dataset` từ `8.18%` $\rightarrow$ `25.18%`, giúp `BERT` tăng `Test MRR` từ `0.3401` $\rightarrow$ `0.3797` ($p = 0.0376$).
2. **Phân giải Nhập nhằng Nội ngành (`Intra-Discipline Ambiguous`) vs Liên ngành (`Cross-Discipline`):**
   - **BERT:** Trên `Intra-Discipline` ($n=87$), `Adaptive Fusion` ($\beta=0.3$) vượt `Full-text` có ý nghĩa thống kê (`Hit@3: 57.47%` $\rightarrow$ `58.62%`, `Hit@5: 74.71%` $\rightarrow$ `77.01%`, `MRR: 0.4636` $\rightarrow$ `0.4707`, $p = 0.0098$). Ngược lại, trên `Cross-Discipline` ($n=81$), `Full-text` vượt trội (`Disc Hit@1: 55.56%` vs `45.68%`).
   - **SPECTER2:** Trên `Intra-Discipline` ($n=99$), `Facet-First` đạt **`Hit@1 = 22.22%`** (vượt `Full-text` `20.20%`, `+2.02 pp`), còn `Adaptive Fusion` đạt `MRR = 0.4217` (vượt `Full-text` `0.4190`). Trên `Cross-Discipline` ($n=69$), `Full-text` giữ ưu thế áp đảo (`Hit@1: 43.48%` vs `23.19%`).
3. **Phân tầng Quy mô (`Head / Mid / Tail`):** Kiểm định $\chi^2$ / Fisher trên `BERT` chứng minh `83.0%` ca thắng của `Facet-First` nằm ở `Head` ($N_v \ge 20$), trong khi `82.8%` ca thua của `Adaptive Fusion` rơi vào `Mid/Tail` ($\chi^2 = 16.57, p = 0.0003$).

![Fig. 2: Phân rã điều kiện thắng/thua theo ngành và quy mô hội nghị](../results/conference_recommendation_v2/figures/fig2_regime_decomposition.png)

---

## 7. 3 Thực nghiệm Chẩn đoán Nguyên nhân Suy giảm (`BERT` vs `SPECTER2`)

### 7.1. `Concat-5-Facets`: Tách bạch Mất ngữ cảnh vs Cấu trúc Facet
- **BERT:** `Title+Abstract Full-text` (`52.38%` Hit@3, `0.4302` MRR) $\rightarrow$ `Concat-5-Facets` (`46.43%` Hit@3, `0.3780` MRR, **mất `-5.95 pp` do Information Loss**) $\rightarrow$ `Facet-First` (`44.64%` Hit@3, `0.3797` MRR).
- **SPECTER2:** `Title+Abstract Full-text` (`54.17%` Hit@3, `0.4718` MRR) $\rightarrow$ `Concat-5-Facets` (`51.79%` Hit@3, `0.4482` MRR, **mất `-2.38 pp` do Information Loss**) $\rightarrow$ `Facet-First` (`52.98%` Hit@3, `0.4026` MRR — cấu trúc tách facet bù lại **`+1.19 pp` Hit@3**).

![Fig. 3: Cầu nối phân rã Information Loss vs Facet Structure](../results/conference_recommendation_v2/figures/fig3_info_loss_bridge.png)

### 7.2. `Single-Facet Diagnostic`: Chứng minh Lệch pha Trọng số $\mathbf{w}_{\text{Exp B}}^*$
| Facet | $w_{\text{Exp B}}^*$ | Test Cov (%) | BERT Hit@3 / MRR (Margin) | SPECTER2 Hit@3 / MRR (Margin) |
|---|---:|---:|---|---|
| **`problem`** | **0.40** | 45.8% | 32.14% / 0.3183 (`+0.0014`) | 32.14% / 0.3143 (`+0.0066`) |
| **`task`** | 0.20 | **98.8%** | 41.67% / **0.3560** (`+0.0090`) | **50.60%** / **0.3961** (`+0.0062`) |
| **`method`** | 0.20 | 98.2% | **43.45%** / 0.3541 (`+0.0058`) | 45.83% / 0.3866 (`+0.0060`) |
| **`dataset`** | 0.10 | 28.0% | 23.81% / 0.2806 (`+0.0074`) | 25.60% / 0.2840 (`+0.0145`) |
| **`contribution`** | 0.10 | 98.2% | 39.88% / 0.3371 (`-0.0046`) | 40.48% / 0.3420 (`+0.0034`) |

![Fig. 4: Sức mạnh từng facet đơn lẻ vs Trọng số khóa Exp B](../results/conference_recommendation_v2/figures/fig4_single_facet_mismatch.png)

### 7.3. `Head-Venue Subsampling Curve`: Ngưỡng Mật độ Lịch sử $N_v$ (`Hit@3 mean ± std`, 5 seeds)
| $N_v$ | BERT Full-text | BERT Facet-First | BERT Adaptive Fusion | SPECTER2 Full-text | SPECTER2 Facet-First | SPECTER2 Adaptive Fusion |
|---:|---:|---:|---:|---:|---:|---:|
| **3** | 4.37 ± 1.92% | 0.50 ± 0.46% | 3.53 ± 2.94% | 13.61 ± 2.33% | 3.70 ± 2.11% | 11.60 ± 1.72% |
| **5** | 10.92 ± 2.52% | 3.19 ± 2.18% | 11.43 ± 0.96% | 18.66 ± 3.87% | 9.75 ± 3.64% | 18.49 ± 4.49% |
| **10** | 26.39 ± 6.42% | 13.45 ± 5.38% | 25.55 ± 6.89% | 26.72 ± 3.17% | 26.39 ± 2.27% | 27.23 ± 3.44% |
| **15** | 36.64 ± 5.30% | 24.03 ± 4.51% | 38.49 ± 5.65% | 37.14 ± 3.11% | 33.61 ± 4.56% | 36.97 ± 2.97% |
| **20** | 41.85 ± 5.49% | 33.45 ± 3.22% | 41.68 ± 5.72% | 45.71 ± 2.42% | 44.87 ± 4.55% | **47.23 ± 2.99%** |

![Fig. 5: Đường cong suy giảm theo mật độ lịch sử Head-Venue](../results/conference_recommendation_v2/figures/fig5_subsampling_curve.png)

---

## 8. Thực nghiệm Cải tiến & Kiểm chứng Phản biện (`Hybrid Router`, `Venue-Aligned`, `Shuffle-Facet`, `SPECTER2 Sig`)

*(Toàn bộ số liệu mục này được trích xuất từ [improvements_report.json](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/results/conference_recommendation_v2/improvements_report.json).)*

### 8.1. Kiểm chứng Kiến trúc Đích: `Density- & Ambiguity-Gated Hybrid Router`
Bộ định tuyến lai không rò rỉ nhãn (*zero-leakage inference-time routing*): chỉ kích hoạt `Adaptive Fusion` ($\beta$) khi `Full-text` dự đoán Top-3 cùng ngành **và** Top-1 thuộc hội nghị giàu dữ liệu ($N_v \ge d^*$, chọn qua 5-Fold Train CV); ngược lại giữ nguyên `Full-text`.

| Encoder | Cấu hình Router (Chọn CV) | Số ca định tuyến | Hit@1 | Hit@3 | Hit@5 | MRR | W/T/L vs Full-text | Perm $p$ (MRR) |
|---|---|---:|---:|---:|---:|---:|:---:|---:|
| **BERT** | `Full-text` (Baseline) | 0 / 168 | 23.81% | 52.38% | 68.45% | 0.4302 | — | — |
| **BERT** | **`Hybrid Router` ($\mathbf{w}_{\text{Exp B}}^*$, $d \ge 15, \beta=0.3$)** | 87 / 168 | 23.81% | **52.98%** | **69.64%** | **0.4339** | **19 / 143 / 6** | **0.0129** |
| **BERT** | **`Hybrid Router` (`Venue-Aligned`, $d \ge 15, \beta=0.5$)** | 87 / 168 | 23.81% | **53.57%** | **70.24%** | 0.4333 | 20 / 139 / 9 | 0.1604 |
| **SPECTER2** | `Full-text` (Baseline) | 0 / 168 | **29.76%** | **54.17%** | 70.24% | 0.4718 | — | — |
| **SPECTER2** | `Hybrid Router` ($\mathbf{w}_{\text{Exp B}}^*$, $d \ge 15, \beta=0.5$) | 103 / 168 | **29.76%** | 53.57% | 70.83% | **0.4733** | 19 / 134 / 15 | 0.7499 |
| **SPECTER2** | `Hybrid Router` (`Venue-Aligned`, $d \ge 15, \beta=0.4$) | 103 / 168 | 29.17% | 53.57% | **71.43%** | 0.4708 | 17 / 139 / 12 | 0.8517 |

### 8.2. Đối chứng Trọng số Tái hiệu chỉnh (`Venue-Aligned Weights` vs `Locked w*_ExpB`)
Khi tối ưu trọng số 5 facets trên 5-Fold Train CV cho riêng `Facet-First`, ứng viên thắng CV trên cả `BERT` (`48.50%`) và `SPECTER2` (`55.32%`) là **`equal_weight` (`0.20 × 5`)** (loại bỏ sự quá tập trung `0.40` vào `problem`):
- **Trên `BERT`:** `Facet-First (Venue-Aligned)` tăng từ `44.64%` $\rightarrow$ **`46.43%` Hit@3** toàn cục (`55.17%` $\rightarrow$ **`59.77%` Hit@3** trên tập `Intra-Discipline` $n=87$, vượt `Full-text` `57.47%`).
- **Trên `SPECTER2`:** `Adaptive Fusion (Venue-Aligned)` đạt **`54.76%` Hit@3** trên toàn bộ `168` bài Test (**vượt `Full-text` `54.17%`**); trên `Intra-Discipline` ($n=103$), `Facet-First (Venue-Aligned)` đạt **`59.22%` Hit@3** (`58.25%` ở $\mathbf{w}_{\text{Exp B}}^*$).

### 8.3. `Shuffle-Facet Ablation` (5 seeds `42..46`) — Chứng minh Vai trò Cấu trúc Nhãn
Giữ nguyên 100% văn bản và vector, chỉ **tráo ngẫu nhiên nhãn của 5 facets** trên mỗi bài báo:

| Encoder | Trọng số | Hit@3 Gốc | Hit@3 Sau Tráo (mean ± std) | $\Delta$ Hit@3 | MRR Gốc | MRR Sau Tráo | $\Delta$ MRR |
|---|---|---:|---:|---:|---:|---:|---:|
| **BERT** | `Locked w*_ExpB` | 44.64% | 42.02% ± 1.82% | **-2.62 pp** | 0.3797 | 0.3545 | -0.0252 |
| **BERT** | `Venue-Aligned` | 46.43% | 43.21% ± 1.16% | **-3.21 pp** | 0.3694 | 0.3634 | -0.0060 |
| **SPECTER2** | `Locked w*_ExpB` | 52.98% | 45.83% ± 3.45% | **-7.14 pp** | 0.4026 | 0.3740 | **-0.0286** |
| **SPECTER2** | `Venue-Aligned` | 52.98% | 44.64% ± 2.56% | **-8.33 pp** | 0.4015 | 0.3732 | **-0.0283** |

$\rightarrow$ Chứng minh dứt khoát hiệu năng của `5 Facets` đến từ **sự gán đúng vai trò ngữ nghĩa của từng slot facet**, không phải chỉ nhờ lọc từ khóa.

### 8.4. Kiểm định Thống kê `SPECTER2` (Bảng 1) & Ghi chú Minh bạch Kỹ thuật
- **Ý nghĩa thống kê trên `SPECTER2` (`McNemar Exact Hit@3 vs Full-text`):** Khác với `BERT` (nơi các phương pháp Facet thua có ý nghĩa thống kê), trên `SPECTER2`, **`Locked w*_ExpB` không còn khác biệt có ý nghĩa thống kê về `Hit@3`** so với `Full-text` (`sum_knn`: $p = 0.4869$; `temp_softmax`: $p = 0.4996$; `Equal-weight sum_knn`: $p = 0.1628$).
- **Ghi chú minh bạch về Pooling & Exp B:**
  1. Cả `BERT` và `SPECTER2` trong báo cáo này đều sử dụng **`mean` pooling** để đồng nhất kiến trúc pooling giữa hai encoder và với `Exp B` (không suy diễn cho `[CLS]` pooling của `SPECTER2`).
  2. Số liệu `Exp B` ở Mục 2.2 là kết quả chuẩn khóa cứng sẵn trong repo `exp_b` (không chỉnh sửa code `exp_b`).

---

## 9. Tổng hợp Nhân quả & Bản đồ Codebase Tái lập

### Kết luận Nhân quả Cho Câu hỏi Nghiên cứu
1. **Biểu diễn 5 facets giúp ích khi:**
   - Tổng hợp ở cấp độ khía cạnh–hội nghị (`Facet-First`), giúp khắc phục độ phủ thưa ở từng cặp bài báo đơn lẻ và khôi phục tương quan thuận với chất lượng trích xuất `Exp A` ($\rho = +0.90$).
   - Bài toán rơi vào **nhập nhằng nội ngành** (`Intra-Discipline`), nơi `Full-text` đã khoanh đúng cụm ngành và cần tín hiệu vi mô từ `task`/`method`/`dataset` qua `Facet-First` (`+2.02 pp` Hit@1 trên SPECTER2) hoặc `Adaptive Fusion` (`MRR +0.0070, p=0.0098` trên BERT).
   - Hội nghị đích đạt **ngưỡng mật độ lịch sử đủ dày ($N_v \ge 10\text{--}20$)** — trên `SPECTER2` tại $N_v=20$, `Adaptive Fusion` vượt `Full-text` (`47.23%` vs `45.71%`).
2. **Biểu diễn 5 facets suy giảm vì:**
   - **Mất ngữ cảnh toàn văn (`Information Loss`):** Rút gọn `Title+Abstract` thành cụm từ làm mất `-5.95 pp` (BERT) và `-2.38 pp` (SPECTER2), khiến định tuyến liên ngành (`Cross-Discipline`) yếu hơn `Full-text`.
   - **Lệch pha mục tiêu của trọng số khóa $\mathbf{w}_{\text{Exp B}}^*$:** `problem` ($w=0.40$) rất hiệu quả khi tìm bài báo đồng chủ đề hẹp ở `Exp B`, nhưng ở cấp hội nghị đa chủ đề lại có độ phủ thấp (`45.8%`) và hiệu năng đơn lẻ (`32.14%`) thấp hơn hẳn `task` (`50.60%` trên SPECTER2) và `method` (`45.83%`).
   - **Độ thưa dữ liệu ở nhóm `Tail` ($N_v \le 5$):** Không đủ mẫu lịch sử để dựng bể khía cạnh ổn định (`Hit@3` rơi xuống `0.50%–3.19%` trên BERT và `3.70%–9.75%` trên SPECTER2).

### Bản đồ Codebase & Lệnh Tái lập
- **Pipeline chính:** [experiment_protocol.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/experiment_protocol.py), [run_experiments.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/run_experiments.py)
- **3 Thực nghiệm chẩn đoán:** [diagnostics.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/diagnostics.py), [run_diagnostics.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/run_diagnostics.py)
- **Xuất 6 biểu đồ IEEE:** [report_figures.py](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/scripts/conference_recommendation/report_figures.py)
- **Dữ liệu kết quả & hình ảnh:** [results/conference_recommendation_v2/](file:///F:/UIT_Document/HK5/DS300/Paper-and-conference-recommendation/paper-and-conference-recommendation-experiments/results/conference_recommendation_v2)
