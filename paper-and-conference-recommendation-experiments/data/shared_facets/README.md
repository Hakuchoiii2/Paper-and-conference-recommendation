# Dữ liệu facet dùng chung cho Exp B và Conference

## Giai đoạn 1

[Validated Silver](validated_silver/validated_silver.jsonl) là bản sao nguyên tệp từ [đầu ra Exp B](../exp_b/data_preparation/output/validated_silver.jsonl). Dùng chung 4.210 ID. Kiểm tra SHA-256 trong [manifest](manifest.json) trước khi thay đổi phiên bản.

[Split Conference v1](../conference_recommendation_dataset/5_mapping_reviewed/splits/temporal_2015_2016_2019_clean_validated_silver_v1/) giữ nguyên ID, thứ tự, văn bản, năm, nhãn và danh mục của bản clean. Cả Train và Test đều ghép bằng paper_id. Mỗi chuỗi facet có nội dung được giữ nguyên trong danh sách một phần tử, chuỗi rỗng thành danh sách rỗng. Giữ nguyên facet_status và paper_validation_status, kể cả 24 bài Train và 10 bài Test NEEDS_REVIEW. Dùng trường facets đã nhúng khi đọc trực tiếp JSONL. Loader Conference cũ có thể ghi đè trường này bằng nguồn Raw mặc định và runner cũ chặn validated_silver.jsonl. Cấu hình thực nghiệm chưa chuyển sang v1.

## Giai đoạn 2

Gemma9B, Llama8B, Qwen14B và Qwen4B chứa nguyên bản papers_facets.jsonl, queries_facets.jsonl và manifest.json từ DATA_EXPB-20261215T152441Z-1-001.zip. Ghép cả Train và Test Conference với papers_facets.jsonl của cùng một model. queries_facets.jsonl là 50 truy vấn Exp B. Giữ nguyên fallback và lỗi validation để phân tích.

[Qwen8B](Qwen8B/) chứa ba tệp nguyên bản từ `combined/Qwen8B` của [kernel Qwen8B Missing 2974 Offline](https://www.kaggle.com/code/khihtn/qwen8b-missing-2974-offline). Bản này giữ nguyên 1.236 bài và 50 truy vấn từ bản gốc, bổ sung 2.974 bài từ Qwen3-8B. Hai lần chạy có chữ ký khác nhau trong `provenance.signature`. [Manifest chung](manifest.json) ghi số bài theo từng chữ ký.

Cả năm model đều đủ 4.210 ID, bao gồm 602 bài Train và 168 bài Test Conference. Qwen8B có 216 bài và 2 truy vấn dùng fallback. Trong số đó, 10 bài có `validation_errors`.
