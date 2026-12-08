# Kaggle E2E: trích xuất facet bằng năm adapter final ExpA

Download hiện dùng thư mục ngắn `downloads/<8 ký tự>/` để tránh đường dẫn Windows
quá dài khi tải `run_state/<model>/workers/<index>/drafts/...`. Các bản tải theo
cấu trúc cũ được giữ nguyên. Sau khi tải thành công, checkpoint vẫn merge vào
`resume_dataset/run_state/<model>/` như trước. CLI tải lỗi giữa chừng có thể để
lại file partial trong downloads và chưa thực hiện merge; không xóa bản tải đó.

## Bản sửa lỗi validator evidence có ký hiệu

`span_fix.py` sửa việc ánh xạ vị trí token khi gold normalizer giữ `+`, `#`,
`C++`, `C#` nhưng offset tokenizer cũ chỉ đếm `\w+`, gây IndexError hoặc cắt sai
evidence. Chỉ cài bản sửa trong bộ nhớ E2E, không sửa runtime final gốc, không
bỏ qua validator hay thay đổi prompt/model. Hash bản sửa được ghi vào scheduler.

Khi cập nhật bản này: Download output trước, CreateResume (hoặc UpdateResume nếu
dataset đã có), bật use_resume, SyncCode → UpdateInput → chờ dataset sẵn sàng →
Push. SyncCode hiện đóng gói thêm span_fix.py. Các checkpoint từ bản một GPU và
hai GPU trước bản sửa được nhận diện bằng hash runner cũ và dùng lại khi input,
decoder, runtime, prompt, adapter và generation khác vẫn khớp. Các bài đã xong
được giữ; bài gây lỗi được chạy tiếp qua bản sửa.

Chạy test Python đầy đủ: `python -m unittest discover -s . -p "test_*.py" -v`.

Hai input văn bản gốc → một model đã fine-tune → hai file facet/model.
Chạy lần lượt năm model sẽ có **10 file JSONL**. Không training lại, không tạo
ground truth relevance và không chạy ranking trong pipeline này.

## Input và cấu hình

Input đã map từ 50 bài mốc v2 và corpus 4.210 bài:

```text
input/queries/queries.jsonl   # Các bài mốc đã chọn (tối đa 50, có thể ít hơn)
input/corpus/papers.jsonl     # Toàn corpus ứng viên, kể cả bài mốc
```

Mỗi dòng phải có đúng ba trường, cùng kiểu ID với ExpA:

```json
{"paper_id":"P000001","title":"Original title","abstract":"Original abstract"}
```

Không truyền facet cũ/nhãn ground truth vào input. Bài mốc phải nằm trong corpus,
có title/abstract giống hệt nhau ở hai file. ID không trùng trong mỗi file.
Pipeline xử lý mỗi ID một lần và dùng chung kết quả cho cả hai đầu ra.
Thiếu văn bản gốc hoặc ID không hợp lệ thì dừng, không tự điền hay cắt nguồn.
Tên file chuẩn là `papers.jsonl` (nếu nguồn của bạn tên `paper.jsonl`, đổi tên khi copy).

Sửa `config.json`:

```json
"owner": "your-kaggle-username",
"selected_model": "Qwen4B"
```

Các giá trị hợp lệ: `Qwen4B`, `Qwen8B`, `Qwen14B`, `Llama8B`, `Gemma9B`.
`selected_model` điều khiển Prepare/Push/Status/Download. Tham số `-Model` là
override tùy chọn. Một kernel riêng cho từng model, tên có hậu tố model.

Adapter/base revision lấy từ `final/adapter/<model>/training_metadata.json`:

| Model | Checkpoint final |
|---|---|
| Qwen4B | checkpoint-105 |
| Qwen8B | checkpoint-105 |
| Qwen14B | checkpoint-70 |
| Llama8B | checkpoint-105 |
| Gemma9B | checkpoint-105 |

Giữ nguyên prompt, policy ba lượt và validator của final ExpA. Decoder mới dùng
NF4, greedy, Qwen non-thinking; Gemma gộp system vào user và dùng eager attention.
Mặc định `gpu_workers: 2`, chạy hai tiến trình: worker 0 dùng T4 số 0, worker 1 dùng
T4 số 1. Mỗi GPU giữ một bản model NF4 và xử lý một nhóm bài riêng. Đây là chia
dữ liệu, không cộng VRAM hai GPU cho một model. Qwen14B vẫn cần smoke test VRAM.
Nếu dùng accelerator chỉ có một GPU, đặt `gpu_workers: 1`.
Mọi model đã được đưa vào dataset để đổi selected_model mà không đóng gói lại.

`max_papers_per_session` là tổng bài mới cho cả hai worker, không phải mỗi GPU.
Chỉ chia bài chưa có record, xen kẽ hai nhóm và không xử lý trùng ID. Tiến trình
chính là bên duy nhất ghi hai file JSONL/manifest; từng worker ghi record riêng
theo paper_id và draft/last_failure trong `workers/<index>/`.

## Cập nhật bản hai GPU khi đã Prepare trước đó

```powershell
.\kaggle.ps1 SyncCode
.\kaggle.ps1 UpdateInput -Message 'dual T4 inference'
# Chờ dataset version xử lý xong, sau đó:
.\kaggle.ps1 Push
```

SyncCode chỉ chép runner/decoder hiện tại vào staging và cập nhật kernel local;
không chép lại input/adapter, không upload. Code đã được sync local trong lần
cập nhật này. Nếu chưa từng upload dataset thì dùng CreateInput thay UpdateInput.

Checkpoint của bản một GPU được nhận diện bằng hash runner cũ cố định và chỉ
được dùng lại khi toàn bộ input, runtime, adapter, prompt, decoder và generation
khác vẫn khớp. Run giữ signature cũ để record/draft tiếp tục hợp lệ và ghi thêm
`scheduler.json` để xác định code scheduler thực tế. Đổi số worker không làm
mất tiến độ; luôn Download và publish checkpoint mới trước khi resume.

## Chuẩn bị và chạy

Máy local cần Kaggle CLI đã đăng nhập. Không ghi token vào config hoặc dataset.
Kaggle cần Internet để cài dependencies và tải base model đúng revision.
Llama/Gemma cần tài khoản HF đã được cấp quyền model, và Kaggle Secret `HF_TOKEN`
được cho phép dùng trong kernel. Lần đầu có thể cần mở kernel trên Kaggle để gắn
Secret rồi chạy lại. Không đưa HF token vào code; không có token thì gated model
sẽ lỗi rõ ràng khi tải.

Chạy các lệnh từ folder này:
# kết nối kaggle ở local
```powershell
kaggle auth login


```powershell
# Sau khi đã đặt đủ hai file input và sửa owner
.\kaggle.ps1 Prepare

# Dataset mặc định private; không dùng --public
.\kaggle.ps1 CreateInput
# Chờ dataset xử lý xong trên Kaggle, rồi:
.\kaggle.ps1 Push
.\kaggle.ps1 Status

# Sau khi kernel kết thúc và output có sẵn
.\kaggle.ps1 Download
```

Prepare chỉ đóng gói local, kiểm tra dữ liệu và đủ adapter. Không tự push.
Push dùng selected_model hiện tại và bắt đầu chạy GPU trên Kaggle.
Không push lại cùng kernel trong khi nó đang chạy; kiểm tra Status trước.
Không chạy song song các phiên cùng model vào cùng checkpoint.

Prepare tạo `staging/input-dataset/payload/` và metadata kernel trong
`staging/kernels/<model>/`. Các thư mục runtime/prompts/adapter là bản sao;
file final gốc được giữ nguyên. Không sửa payload của một run đang resume.

Update dataset khi đã chủ động chuẩn bị nội dung staging mới:

```powershell
.\kaggle.ps1 UpdateInput -Message 'new input release'
```

Nếu input/runtime/prompt/adapter đổi, dùng run mới cùng resume dataset mới hoặc
tắt resume. Signature sẽ từ chối tiếp tục từ trạng thái của dữ liệu/model khác.
Prepare từ chối trộn vào payload đã có; hãy giữ staging cũ làm bản lưu trước khi
chuẩn bị release mới. Thay selected_model, budget hoặc use_resume không cần Prepare lại.

## Resume sau phiên hoặc qua tuần

Mặc định mỗi phiên tối đa 100 bài mới và budget 18.000 giây với vùng dự phòng
1.800 giây. Đây là budget do người dùng đặt, không phải cam kết quota Kaggle.
Script kiểm tra budget trước mỗi bài, hoàn tất bài đang xử lý rồi thoát bình thường
để output có thể được lưu. Chi phí mỗi bài tối đa ba lượt generation theo policy ExpA.
Hạ `max_papers_per_session` cho smoke test (ví dụ 1–2 bài).

1. Sau phiên kết thúc, chạy Download. Kết quả được lưu ở folder downloads riêng
   và checkpoint được merge vào `resume_dataset/run_state/<model>/`.
2. Lần đầu publish checkpoint:

```powershell
.\kaggle.ps1 CreateResume
```

3. Đặt `"use_resume": true` trong config, chờ dataset xử lý xong rồi Push lại.
4. Các phiên sau: Download → UpdateResume → chờ dataset sẵn sàng → Push.

```powershell
.\kaggle.ps1 Download
.\kaggle.ps1 UpdateResume -Message 'checkpoint after session'
.\kaggle.ps1 Push
```

Khi hết quota tuần, giữ input và resume dataset, đợi quota khả dụng rồi Push.
Không có job tự chờ quota/tự chạy lại. Chuyển selected_model và Push để chạy model
khác; resume dataset có thể giữ trạng thái của cả năm model.

### Chuyển resume sang tài khoản Kaggle khác

Checkpoint phải được tải về máy từ tài khoản cũ trước; dataset private và kernel
của tài khoản cũ không tự chuyển quyền sở hữu. Không cần chạy lại Prepare nếu
payload staging hiện tại vẫn đúng.

1. **Tài khoản cũ:** tải output và merge checkpoint về máy. 

```powershell
.\kaggle.ps1 Download 
```

  Lệnh này merge vào `resume_dataset/run_state/'model đang chạy'/`. Đảm bảo output của phiên
  đã được Kaggle công bố trước khi Download.

2. **Đăng nhập tài khoản mới:**

```powershell
kaggle auth login
kaggle auth login --force (nếu đang sài cùng trình duyệt với acc cũ)
```

  Hoàn tất đăng nhập bằng tài khoản mới theo hướng dẫn của Kaggle CLI. Không chia
  sẻ hoặc ghi Kaggle token vào README/config.

3. **Đổi owner và bật resume:** mở `config.json`, đổi `owner` thành username Kaggle
   mới và đặt `use_resume` thành `true`. Trong
   `staging/input-dataset/dataset-metadata.json`, đổi phần owner của trường `id`
   thành username mới, giữ nguyên `input_slug`. Làm tương tự với trường `id` trong
   `resume_dataset/dataset-metadata.json`, giữ nguyên `resume_slug`.

   `resume_dataset/dataset-metadata.json` được tạo sau lần Download. Nếu chưa có
   file này, quay lại tài khoản cũ và hoàn tất Download trước. Giữ nguyên các slug
   nếu chúng chưa được dùng trong tài khoản mới.

4. **Tạo input dataset riêng tư dưới tài khoản mới:**

```powershell
.\kaggle.ps1 CreateInput
```

  Nếu input dataset đã tồn tại dưới tài khoản mới, dùng lệnh cập nhật:

```powershell
\.\kaggle.ps1 UpdateInput -Message 'copy input to new account'
```

5. **Đăng checkpoint lên resume dataset của tài khoản mới:** lần đầu dùng:

```powershell
\.\kaggle.ps1 CreateResume
```

  Nếu resume dataset đã tồn tại dưới tài khoản mới, dùng:

```powershell
\.\kaggle.ps1 UpdateResume -Message 'migrate resume checkpoint'
```

6. **Chạy tiếp:** chờ Kaggle xử lý xong cả input và resume dataset, sau đó push
  kernel. Chọn model cần resume bằng config hoặc `-Model`:

```powershell
\.\kaggle.ps1 Push -Model Qwen4B
```

  Lệnh Push tạo/cập nhật kernel theo owner mới và gắn dataset của tài khoản đó.
  Kiểm tra trên Kaggle rằng hai dataset đã tạo/cập nhật thành công trước khi Push;
  một số lỗi từ máy chủ có thể không được CLI báo bằng exit code khác 0.

Không dùng tùy chọn public để chuyển dữ liệu. Trước khi Push, xác nhận `owner` và
các trường `id` trong metadata đều trỏ đến username mới; không xóa checkpoint local
cho đến khi dataset resume mới được tạo/cập nhật thành công.

Mỗi bài hoàn thành có record và checksum; signature bao gồm input, generation,
prompt, runtime, decoder và bytes của adapter. Có cả draft của lượt đầu để dùng
lại khi bài chưa hoàn tất. Resume sẽ kiểm tra signature/checksum và bỏ qua bài xong.

**Giới hạn:** file trong working chỉ là checkpoint của phiên hiện tại. Muốn bền
qua phiên phải có output Kaggle đã lưu và publish resume dataset. Nếu bị kill
cứng/thu hồi GPU trước khi output được lưu, tiến độ kể từ checkpoint đã publish
có thể mất. Không thể bảo đảm phục hồi mọi lần ngắt do quota. Download chỉ lấy
output đã được Kaggle công bố, không phải đồng bộ trực tiếp từ phiên đang chạy.

## Đầu ra

```text
run_state/<model>/
  run.json
  records/<paper_id>.json
  workers/0/drafts/<paper_id>.json
  workers/1/drafts/<paper_id>.json
  scheduler.json
  assignments.json
  queries_facets.jsonl
  papers_facets.jsonl
  manifest.json
```

Hai file chính chứa paper_id/title/abstract, `facets` dạng chuỗi cho năm trường,
`facet_status`, fallback, validation_errors và provenance. Record đầy đủ giữ audit
và thông tin từng lượt; không ép model luôn phải sinh đủ năm facet. Facet không
có bằng chứng được để rỗng. Đọc fallback_ids trong manifest khi đánh giá chất lượng.
`facet_status=PRESENT` chỉ biểu thị có text, không phải xác nhận human review.

Manifest partial liệt kê missing_ids. Chỉ dùng bản complete để so sánh toàn corpus.
Khi Download merge từ phiên cũ, JSONL tổng có thể phản ánh phiên đó; phiên resume
tiếp theo tái xuất JSONL từ toàn bộ records đã merge trước khi chạy tiếp.

## Kiểm tra

```powershell
python -m unittest discover -s . -p test_pipeline.py -v
.\test_kaggle.ps1
```

Tests CPU kiểm tra input overlap, nguồn thay đổi, partial export và resume khác
signature. Test PowerShell dùng CLI giả lập để kiểm tra chọn model, override,
metadata private, truyền tham số CLI và chặn thiếu input; không upload.
Smoke GPU và xác nhận adapter/model cần thực hiện trên Kaggle sau khi
có hai input. Chưa có input nên chưa chạy inference thật.

CLI tham chiếu chính thức:
[kernel metadata](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels_metadata.md),
[kernels](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md),
[datasets](https://github.com/Kaggle/kaggle-cli/blob/main/docs/datasets.md).
