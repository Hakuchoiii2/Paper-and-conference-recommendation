# Kết quả hội nghị · Chương 6

Lần chạy `run_001` dùng 602 bài lịch sử, 168 bài Test và 30 hội nghị. Đọc [hướng dẫn thực nghiệm](../../../docs/CONFERENCE_GUIDE.md) để chạy riêng trên máy khác. Các tệp JSON và CSV giữ nguyên giá trị gốc. Nhân Hit và tỷ lệ fallback với 100 khi trình bày theo %, giữ MRR trên thang 0–1.

| Bảng báo cáo | Tệp và cách đọc |
|---|---|
| 6.1a–c | [fixed_hparams_summary.csv](stage1/fixed_hparams_summary.csv) gồm 48 dòng, ba encoder × BO1–BO4 × bốn phép gộp. Dùng k = 30, τ = 0,05, p = 0,5 và m = 3 cho các phép gộp tương ứng. |
| 6.2a–c | [table2](fixed_hparams_tables_2_3.json) gồm `bo4` kết hợp, `bo3` tối ưu và `bo2` đều. Lấy tỷ lệ bù Full theo extractor từ [table2_pure_bo3](analysis_4_tables.json) và F1 từ [Exp A](../../../data/exp_a/final/results/llm_experiment_metrics.csv). |
| 6.3 | [table3a và table3b](fixed_hparams_tables_2_3.json) so sánh ba chính sách thiếu facet và chuyển trọng số BO3 từ B. |
| 6.4a–b | [fixed_hparams_table4.json](fixed_hparams_table4.json) phân tích cùng/khác cụm ngành, Disc Hit@1 và Hit@3 của nhóm lớn, vừa, nhỏ. |

## Cấu hình và dự đoán

[Lock](stage1/lock.json) chọn SPECTER2, BO4, `temp_softmax`, α = 0,3, k = 30 và τ = 0,05. Trọng số Problem, Task, Method, Dataset, Contribution lần lượt là 0,1 / 0,4 / 0 / 0,5 / 0. [Silver](stage1/reference.json) đạt Hit@3 53,57% và MRR 0,4618. [Năm tệp Stage 2](stage2/) lưu thứ hạng theo bài cho cấu hình 6.2a.

[summary.csv](stage1/summary.csv) lưu các phương án thắng qua thẩm định chéo trong từng tổ hợp. Khi đối chiếu bảng 6.1, dùng bản `fixed_hparams_summary.csv`. Các tệp `cv_*.json` và `test_*.json` lưu chi tiết quá trình chọn và đánh giá. Các tệp `fixed_hparams_*` là kết quả phân tích bổ sung đi kèm lần chạy. Hai lệnh Stage 1 và 2 trong repo không tự xuất các bảng bổ sung này. Cache vector có thể tạo lại và được loại khỏi Git.
