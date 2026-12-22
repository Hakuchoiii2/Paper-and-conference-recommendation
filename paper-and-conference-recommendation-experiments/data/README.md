# Dữ liệu DS300

| Nguồn | Vai trò trong báo cáo |
|---|---|
| [Corpus](processed/README.md) · [Nguồn](raw/README.md) | 4.207 bản ghi CSFCube trừ 25 bản trùng, cộng 28 SciFact, được 4.210 bài. Dùng `paper_id` để ghép các nguồn. |
| [Gold400](exp_a/final/README.md) | 3.346 khái niệm sau rà soát. Train 280, Valid 60, Test 60 cho Exp A. |
| [Validated Silver và năm LLM](shared_facets/README.md) | Stage 1 dùng nguồn đã kiểm duyệt. Stage 2 dùng từng nguồn thô trên cả hai phía. |
| [Exp B](exp_b/multifacet_v1/README.md) | 50 bài mốc, 210.450 cặp, 86 truy vấn Dev và 201 Test. Cần release ngoài Git khi chạy lại. |
| [Hội nghị](conference_recommendation_dataset/README.md) | 602 bài lịch sử và 168 bài Test thuộc 30 hội nghị. |

Validated Silver xuất phát từ Qwen3-4B-Instruct-2507, kiểm tra bằng MiniLM và Qwen3-4B, sau đó rà soát và kiểm tra mẫu 5% các trường hợp tự động chấp nhận. Việc chia 280/120 để kiểm tra nhãn Silver tách biệt với split 280/60/60 của A.

**LEGACY** · Các bộ mock B–E, nhãn overlap và split hội nghị 186 bài Test chỉ phục vụ đối chiếu lịch sử. [Hướng dẫn chạy](../docs/RUN_EXPERIMENTS.md).
