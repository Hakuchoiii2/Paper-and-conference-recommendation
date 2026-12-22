> **LEGACY · Thử nghiệm B trước release reviewed_20261214.** Xem [tài liệu dùng cho báo cáo DS300](../multifacet_v1/README.md).

# EXP-B Paper Ranking

EXP-B so sánh ba cách tìm bài báo liên quan từ một bài truy vấn: Full-text Embedding, Equal-weight Facet Ranking và Weighted Facet Ranking. Cả ba dùng BERT Base Uncased và cùng tập query. DEV có 15 query để chọn cấu hình Weighted. TEST có 35 query để so sánh kết quả sau khi khóa trọng số.

## 1. Ranking nhận dữ liệu gì?

Các đường dẫn bên dưới tính từ thư mục gốc repo và được khai báo trong [ranking_config.json](config/ranking_config.json).

| File | Vai trò |
|---|---|
| `data/exp_b/data_preparation/output/validated_silver.jsonl` | Xác định corpus ứng viên theo `paper_id`. Cung cấp nội dung và trạng thái cho 5 facet. |
| `data/exp_b/data_preparation/input/papers.jsonl` | Cung cấp title và abstract gốc để Full-text tạo embedding. |
| `ground_truth_generation/output/query_split.json` | Cung cấp ID của 15 query DEV và 35 query TEST. Các query lấy dữ liệu bài báo theo ID. |
| `ground_truth_generation/output/consensus_top100_all_queries.json` | Ground truth chính thức đã review; `final_grade` là grade 0–3 của mỗi cặp trong top 100/query. |

Năm facet gồm `problem` (vấn đề nghiên cứu), `task` (nhiệm vụ), `method` (phương pháp), `dataset` (bộ dữ liệu) và `contribution` (đóng góp). Ranker xét corpus ứng viên theo từng query và loại chính bài query khỏi kết quả. Consensus top 100/query là tập cặp đã được chấm dùng cho evaluation.

## 2. BERT tạo embedding như thế nào?

| Cấu hình | Giá trị | Tác dụng |
|---|---|---|
| `model.name` | `google-bert/bert-base-uncased` | Checkpoint dùng chung cho ba phương pháp. |
| `model.embedding_dim` | `768` | Kích thước mỗi vector. Script kiểm tra kích thước encoder trả về. |
| `model.pooling` | `mean` | Trung bình vector token, bỏ qua token padding theo attention mask. |
| `model.batch_size` | `16` | Số văn bản đưa vào mỗi batch. |
| `model.normalize_embeddings` | `true` | Khai báo chuẩn hóa L2. Script hiện truyền trực tiếp `normalize_embeddings=True` khi encode. |

Với mỗi bài, script tạo **một vector từ title và abstract** cho Full-text. Sau đó script encode **riêng nội dung từng facet** có text và trạng thái `PRESENT`. Một bài có đủ dữ liệu sẽ có tối đa năm vector facet, mỗi vector 768 chiều. Mỗi loại facet có một ma trận vector và một mask đi kèm. Mask xác định hàng nào có facet dùng được khi tính điểm.

Ví dụ, bài query về phát hiện tin giả có `problem = Fake news detection` và `method = Deep learning`. Ranker so vector `problem` của query với vector `problem` của candidate, rồi làm tương tự cho `method` và các facet chung còn lại. Với vector đã chuẩn hóa L2, tích vô hướng cho ra cosine similarity.

## 3. Ba phương pháp tính điểm

| Phương pháp | Cách tính |
|---|---|
| Full-text Embedding | Cosine giữa hai vector title + abstract. |
| Equal-weight Facet | Trung bình cosine của các facet chung. Mỗi facet có trọng số 0,2. |
| Weighted Facet | Tổng cosine nhân trọng số, chia cho tổng trọng số của các facet chung. |

Với tập facet chung là `V`, điểm facet được tính bằng `sum(w[f] * cosine[f] for f in V) / sum(w[f] for f in V)`. Ví dụ, Weighted A dùng trọng số `0.4 / 0.2 / 0.2 / 0.1 / 0.1` theo thứ tự năm facet. Nếu chỉ thiếu `dataset`, tổng trọng số còn `0.9`. Cả hai ranker facet loại cặp thiếu toàn bộ facet chung khỏi Top-K. Điểm của các cặp hợp lệ được giữ kể cả khi cosine âm.

Ranker sắp xếp theo điểm giảm dần và lưu tối đa **100 bài mỗi query** theo mặc định. Mỗi dòng JSONL mô tả kết quả của một query, gồm `query_id`, `method`, `split`, `candidate_count` và mảng `ranking`. Mỗi phần tử trong mảng có `candidate_id`, `rank` và `score`. Bản ghi Weighted có thêm `weights`. Điểm `score` dùng để sắp xếp, còn grade 0–3 nằm trong qrels.

## 4. Chạy ranking và evaluation với consensus ground truth

Chạy từ thư mục `data/exp_b`. DEV thử Weighted A/B và khóa cấu hình có nDCG@10 cao hơn. TEST dùng trọng số đã khóa để so sánh với Full-text và Equal-weight.

```powershell
python -X utf8 .\ranking\scripts\02_prepare_embeddings.py
python -X utf8 .\ranking\run_dev_test.py dev
python -X utf8 .\ranking\run_dev_test.py test
```

Hai lượt dùng trực tiếp `final_grade` của 5.000 cặp consensus. Mỗi query có 4.209 ứng viên sau khi loại chính bài mốc. Cặp không có facet chung được xếp cuối với điểm quy ước -2. Khi tính metric, ứng viên chưa có nhãn consensus nhận gain 0. Đọc `Judged_Coverage@10` cùng nDCG@10 và hiểu Recall là recall trên các bài relevant đã được chấm.

### Grid search on DEV

```bash
python -X utf8 ranking/run_dev_test.py tune --grid-step 0.05
python -X utf8 ranking/run_dev_test.py test --grid-search
```

The search uses the existing BERT facet cache, positive weights summing to one,
and DEV nDCG@10 for selection. It includes the original Weighted A/B and keeps
Equal-weight as a separate baseline. Use `--grid-step 0.10` for a coarser grid.
The grid results, locked weights, and TEST metrics are under
`ranking/reports/bert_base_uncased/consensus_dev_test/grid_search/`.

### TF-IDF baseline

```bash
python -X utf8 ranking/run_dev_test.py test --grid-search --tfidf
```

TF-IDF uses title and abstract with the repository's word unigram TF-IDF and
cosine similarity. It ranks the same corpus and adds `tfidf` to TEST metrics
and writes the full ranking to `tfidf.jsonl`. Use `dev --tfidf` for DEV.

Add `--tfidf-facets` for facetwise TF-IDF over `validated_silver.jsonl`.
Each facet has its own corpus vocabulary and IDF. The ranker compares
corresponding facets with cosine similarity and averages the scores of
pairs with tokens on both sides, regardless of facet status. Candidates
without a shared scorable facet rank last with a score of -2.
The command writes `tfidf_facets.jsonl` and adds `tfidf_facets` to metrics.

## 5. Vai trò từng file trong thư mục Ranking

### Code và cấu hình

| File | Vai trò |
|---|---|
| [config/ranking_config.json](config/ranking_config.json) | Khai báo encoder, cache, input/output, trọng số mặc định và thông số đánh giá. |
| [run_dev_test.py](run_dev_test.py) | DEV chọn trọng số và TEST đánh giá bằng consensus. |
| [run_independent_test.py](run_independent_test.py) | Luồng chấm Qwen cũ; không dùng cho consensus ground truth. |
| [run_ranking_pipeline.py](run_ranking_pipeline.py) | Runner tổng quát cho bảy script. Có `--check-only`, `--dev-only`, `--test-only`, `--skip-embeddings` và `--top-k`. Các lượt của runner này dùng chung đường dẫn output. |
| [scripts/01_load_ranking_data.py](scripts/01_load_ranking_data.py) | Kiểm tra Validated Silver, split query và file qrels của runner tổng quát. |
| [scripts/02_prepare_embeddings.py](scripts/02_prepare_embeddings.py) | Tạo và cache vector Full-text, vector facet, mask và danh sách ID. |
| [scripts/03_fulltext_ranking.py](scripts/03_fulltext_ranking.py) | Xếp hạng bằng vector title + abstract. |
| [scripts/04_equal_weight_ranking.py](scripts/04_equal_weight_ranking.py) | Xếp hạng bằng trung bình cosine của các facet chung. |
| [scripts/05_weighted_ranking.py](scripts/05_weighted_ranking.py) | Xếp hạng bằng cosine có trọng số và ghi thêm file gộp các kết quả. |
| [scripts/06_evaluate_ranking.py](scripts/06_evaluate_ranking.py) | Tính metric từ thứ hạng, hỗ trợ qrels cũ hoặc consensus ground truth qua `--consensus-ground-truth`. |
| [scripts/07_analyze_results.py](scripts/07_analyze_results.py) | Tạo báo cáo Markdown từ metrics của runner tổng quát. |
| [input/README.md](input/README.md) | Mô tả các file đầu vào của module Ranking. |
| `input/query_split.template.json`, `input/human_qrels.template.jsonl` | Mẫu cấu trúc split và qrels. Đường dẫn dữ liệu thực tế nằm trong config. |

### Cache và đầu ra

| File hoặc nhóm file | Nội dung |
|---|---|
| `intermediate/bert_base_uncased/paper_embeddings/fulltext_embeddings.npy` | Ma trận vector BERT của title và abstract. |
| `intermediate/bert_base_uncased/facet_embeddings/facet_<facet>_embeddings.npy` | Một ma trận vector riêng cho mỗi loại facet. |
| `intermediate/bert_base_uncased/facet_embeddings/facet_<facet>_mask.npy` | Mask cho biết bài nào có facet hợp lệ trong ma trận tương ứng. |
| `paper_ids.json` trong mỗi thư mục cache | Ánh xạ vị trí hàng của ma trận sang `paper_id`. |
| `reports/bert_base_uncased/consensus_dev_test/locked_weights.json` | Trọng số được chọn và điểm DEV dùng để chốt cấu hình. |
| `reports/bert_base_uncased/consensus_dev_test/{dev,test}/` | Các file thứ hạng theo phương pháp, `combined.jsonl` và `metrics.json`. |
| `reports/bert_base_uncased/dev_test/independent_test/` | `qrels.jsonl` do Qwen chấm và `metrics.json` của đánh giá độc lập trên TEST. |
| `output/fulltext_ranking.jsonl`, `output/equal_weight_ranking.jsonl`, `output/weighted_ranking.jsonl` | Ba bảng xếp hạng theo đường dẫn mặc định của runner tổng quát. |
| `output/final_ranking_results.jsonl` | Các bản ghi xếp hạng của ba phương pháp được ghép chung. |
| `reports/ranking_metrics.json`, `reports/ranking_comparison.csv`, `reports/RANKING_ANALYSIS.md` | Báo cáo JSON, bảng so sánh CSV và phân tích Markdown của runner tổng quát. |

Các thư mục cache `intermediate/paper_embeddings/` và `intermediate/facet_embeddings/` thuộc lượt MiniLM trước đó. Cấu hình BERT đọc cache trong `intermediate/bert_base_uncased/`.
