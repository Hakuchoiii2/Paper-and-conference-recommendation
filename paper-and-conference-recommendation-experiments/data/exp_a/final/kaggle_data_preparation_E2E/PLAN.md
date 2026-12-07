# Kế hoạch E2E

- Giữ nguyên runtime, prompt và adapter final ExpA; đóng gói bản sao vào dataset private.
- Hai input JSONL: input/queries/queries.jsonl và input/corpus/papers.jsonl, chỉ paper_id/title/abstract.
- Kiểm tra ID, nội dung và overlap: bài mốc phải nằm trong corpus và có cùng nguồn.
- Mỗi kernel chạy một trong năm adapter, NF4 inference, dùng chính policy ba lượt ExpA.
- Checkpoint từng bài bằng signature nguồn/model/prompt/runtime/adapter; xử lý một lần cho ID trùng hai input.
- Export hai JSONL/model cùng manifest partial/complete. Không dùng nhãn relevance làm input.
- Dừng chủ động theo budget; tải output và xuất resume dataset để tiếp tục ở phiên/tuần sau.
- PowerShell: Prepare, Create/UpdateInput, Push, Status, Download, Create/UpdateResume.
- Kiểm thử CPU về input, checkpoint, exports; kiểm tra cú pháp PowerShell. GPU smoke cần chạy Kaggle sau khi có input và credentials.
