# Hướng dẫn thực nghiệm khuyến nghị hội nghị

**Mục tiêu** là đo xem việc thay LLM trích xuất 5 khía cạnh khoa học ảnh hưởng thế nào đến thứ hạng hội nghị. Mỗi bài Test có một nhãn là hội nghị đã xuất bản bài đó. Hệ thống xếp hạng 30 hội nghị dựa trên các bài đã công bố trước đó.

| Bạn muốn làm gì? | Bắt đầu từ đâu? |
|---|---|
| Kiểm tra nhanh môi trường và dữ liệu | Mục 1, chạy TF-IDF với `--smoke` |
| So sánh các phương pháp và chọn cấu hình | Mục 3, chạy GĐ1 với `--model all` |
| So sánh các LLM khi đã có `lock.json` | Mục 4, chạy GĐ2 |
| Đọc kết quả hoặc xử lý lỗi | Mục 5 và 6 |

```mermaid
flowchart TD
    A["602 bài lịch sử · 168 bài truy vấn · 30 hội nghị"] --> B["GĐ1 · Validated Silver"]
    B --> C["5-fold CV trên 602 bài · BO1–BO4 × 4 cách tổng hợp"]
    C --> D["Khóa cấu hình tốt nhất có dùng facet"]
    D --> E["Đánh giá tham chiếu trên 168 bài"]
    D --> F["GĐ2 · Thay cùng một LLM ở cả Train và Test"]
    F --> G["So sánh thứ hạng trên cùng 168 bài"]
```

## 1. Chạy thử từ đầu

Mở PowerShell tại thư mục `paper-and-conference-recommendation-experiments`. Các lệnh dưới đây dùng Python 3.11+ và chạy module bằng `python -m`. Nếu đã có môi trường Exp B phù hợp, dùng lại môi trường đó. Để tạo môi trường riêng cho TF-IDF trên Windows, chạy:

```powershell
python -m venv .venv-conference
.\.venv-conference\Scripts\Activate.ps1
python -m pip install numpy scikit-learn
```

Kiểm tra nguồn dữ liệu và chạy thử. Lưới rút gọn vẫn dùng đủ 602 bài Train, 168 bài Test và 5 fold.

```powershell
python -c "from scripts.conference_recommendation.common import dataset,fingerprint; print(fingerprint()['split']); print([len(x) for x in dataset()])"
python -m scripts.conference_recommendation.stage1.run --model tfidf --smoke
$smoke = 'results/conference_multifacet_v1/smoke'
(Import-Csv "$smoke/summary.csv").Count
(Get-Content "$smoke/lock.json" -Raw | ConvertFrom-Json).smoke
```

Kết quả mong đợi lần lượt là tên split có đuôi `clean_validated_silver_v1`, kích thước `[602, 168, 30, 770]`, **16 dòng** và `True`. GĐ2 từ chối lock chạy thử. Không dùng bảng này làm kết quả chính thức.

Để chạy đủ ba encoder, cài PyTorch phù hợp máy và các gói dense như [hướng dẫn Exp B](../data/exp_b/multifacet_v1/README.md). Nếu môi trường chưa có các gói này, có thể bắt đầu với:

```powershell
python -m pip install torch sentence-transformers transformers adapters
python -c "import torch, sentence_transformers, adapters, transformers; print('CUDA', torch.cuda.is_available())"
```

Lần đầu chạy dense cần tải model hoặc có sẵn cache. Nếu CUDA trả về False, kiểm tra môi trường PyTorch trước khi chạy dài. `--batch-size` mặc định là 16.

## 2. Dữ liệu và cách tính điểm

[Split Validated Silver v1](../data/conference_recommendation_dataset/5_mapping_reviewed/splits/temporal_2015_2016_2019_clean_validated_silver_v1/manifest.json) giữ nguyên ID, nhãn và thứ tự của split clean. Train gồm các bài đến hết năm 2015. Test gồm các bài từ 2016 đến 2019, đã loại 15 bài trùng Train và 3 bài trùng Validation của adapter Exp A. Trong 770 bài vẫn có 24 bài Train và 10 bài Test mang trạng thái `NEEDS_REVIEW`.

| Nguồn | Công dụng |
|---|---|
| [Corpus Exp B](../data/exp_b/data_preparation/input/papers.jsonl) | Title và Abstract gốc, liên kết qua `paper_id` |
| [Validated Silver](../data/shared_facets/validated_silver/validated_silver.jsonl) | GĐ1 dùng cùng nguồn cho cả Train và Test. Loader đối chiếu với split và lấy thêm evidence theo Exp B |
| [Danh mục nguồn LLM](../data/shared_facets/manifest.json) | GĐ2 đọc `papers_facets.jsonl` của từng model cho cả hai tập. File `queries_facets.jsonl` chỉ dành cho 50 truy vấn Exp B |

Một bài mới được so với từng bài lịch sử. Mỗi cặp có điểm **G** từ Title + Abstract và năm điểm facet **F** theo thứ tự Problem, Task, Method, Dataset, Contribution. Nếu một bên thiếu một facet hoặc TF-IDF không biểu diễn được facet đó, riêng điểm F tương ứng được thay bằng G.

| Phương pháp | Điểm cho một cặp bài |
|---|---|
| BO1 | G, mốc so sánh Full-text |
| BO2 | Trung bình đều năm điểm F |
| BO3 | Tổng năm điểm F nhân trọng số tối ưu trên CV |
| BO4 | α × G + (1 − α) × tổng điểm F có trọng số |

Ví dụ, nếu G = 0,60 và năm điểm F là 0,80, 0,70, 0,90, thiếu Dataset, 0,50 thì BO2 đạt (0,80 + 0,70 + 0,90 + 0,60 + 0,50) / 5 = **0,70**.

Sau đó hệ thống gộp điểm bài báo theo hội nghị. Với `sum_knn`, hệ thống cộng điểm K láng giềng. `temp_softmax` dùng trọng số mũ theo nhiệt độ. `prior_norm` còn chia điểm cho số bài lịch sử của hội nghị lũy thừa `prior_power`. `per_venue_top_m` lấy trung bình m bài tốt nhất riêng từng hội nghị, hoặc tất cả nếu có ít hơn m bài. Tham số `alpha` của BO4 và `prior_power` có vai trò riêng.

## 3. GĐ1 · Kiểm chứng lợi ích của facet

Mỗi lần chạy chính thức nên dùng thư mục riêng. Chạy lại cùng đường dẫn có thể ghi đè lock và kết quả. Ví dụ sau giữ toàn bộ kết quả của lần chạy trong `$run`.

```powershell
$run = 'results/conference_multifacet_v1/run_001'
python -m scripts.conference_recommendation.stage1.run --model all --batch-size 16 --output $run
if ($LASTEXITCODE -ne 0) { throw 'GĐ1 chưa hoàn tất' }
$lock = Get-Content "$run/stage1/lock.json" -Raw | ConvertFrom-Json
$lock.model
$lock.config
$lock.cv
(Import-Csv "$run/stage1/summary.csv").Count
```

- `all` chạy TF-IDF, Sentence-BERT `all-mpnet-base-v2` và SPECTER2 với adapter `allenai/specter2` và CLS. Nếu chọn riêng `tfidf`, `sentence-bert` hoặc `specter2`, lock chỉ xét encoder đó. Ba lần chạy riêng không tự tạo lock chung.
- CV phân tầng theo hội nghị trên 602 bài, 5 fold, seed 42. TF-IDF chỉ học từ tập tham chiếu trong mỗi fold. BO3 và BO4 tìm trọng số độc lập trên 1.001 bộ bước 0,1. BO4 thử 11 giá trị α từ 0 đến 1.
- Mỗi encoder thử 12.014 cấu hình tính điểm × 81 cấu hình tổng hợp. Bảng cuối giữ 16 cấu hình mỗi encoder, tổng cộng **48 dòng** khi chạy `all`. Đây là số dòng báo cáo sau chọn tham số.
- Chọn theo trung bình Hit@3 trên CV, tiếp đến MRR và Macro-Hit@3. Lock dành cho GĐ2 chỉ chấp nhận BO2, BO3 hoặc BO4 có α < 1. BO1 hoặc BO4 có α = 1 không phụ thuộc vào extractor.
- Lock được ghi trước khi đánh giá Test. Kiểm tra cả `reference.json` và `summary.csv` sau khi tiến trình kết thúc. Không chọn lại cấu hình bằng điểm Test.

## 4. GĐ2 · Thay LLM cho cả kho lịch sử và truy vấn

Nếu mở cửa sổ PowerShell mới, đặt lại `$run` giống GĐ1. Kiểm tra danh mục trước khi chạy:

```powershell
$run = 'results/conference_multifacet_v1/run_001'
$registry = Get-Content data/shared_facets/manifest.json -Raw | ConvertFrom-Json
$registry.models.PSObject.Properties | ForEach-Object {
    [pscustomobject]@{ Model = $_.Name; Status = $_.Value.status; Papers = $_.Value.count }
}
```

Khi Qwen8B còn `partial`, có thể chạy riêng bốn nguồn hoàn chỉnh:

```powershell
python -m scripts.conference_recommendation.stage2.run --lock "$run/stage1/lock.json" --output $run --extractors Gemma9B Llama8B Qwen14B Qwen4B
```

Khi cập nhật Qwen8B, giữ nguyên bản `partial` để đối chiếu. Kiểm tra file tổng có 4.210 ID duy nhất, đúng văn bản, đủ 770 ID Conference và xác minh nguồn model của phần chạy bù. Đặt bản đầy đủ trong `data/shared_facets/Qwen8B/`. Cập nhật `models.Qwen8B` trong [manifest dùng chung](../data/shared_facets/manifest.json) với `path`, `status`, `count`, `queries` và `sha256` thực tế. Tính mã băm bằng:

```powershell
(Get-FileHash data/shared_facets/Qwen8B/papers_facets.jsonl -Algorithm SHA256).Hash.ToLowerInvariant()
```

Nếu đã chạy bốn model với cùng lock, chỉ cần bổ sung Qwen8B. Nếu chưa chạy model nào và đủ năm nguồn, bỏ tham số `--extractors` để chạy tất cả.

```powershell
python -m scripts.conference_recommendation.stage2.run --lock "$run/stage1/lock.json" --output $run --extractors Qwen8B
```

GĐ2 giữ nguyên encoder, trọng số và cách gộp điểm. Mỗi model thay cả 602 bài Train và 168 bài Test. Vì vậy kết quả phản ánh ảnh hưởng của thay đổi toàn hệ thống. Không thể tách riêng ảnh hưởng phía truy vấn từ phép thử này. Với TF-IDF, từ vựng và IDF được học lại trên Train của mỗi nguồn.

## 5. Đọc kết quả

| File trong thư mục lần chạy | Cách dùng |
|---|---|
| `stage1/cv_<model>.json` | Tham số thắng CV theo từng tổ hợp và điểm từng fold |
| `stage1/summary.csv` | So sánh BO1 với BO2–BO4 khi giữ cùng encoder và cách gộp điểm |
| `stage1/test_<model>.json` | Xem thứ hạng 30 hội nghị của từng bài theo từng cấu hình |
| `stage1/lock.json` | Xác nhận encoder, cấu hình, điểm CV và phiên bản nguồn đã khóa |
| `stage1/reference.json` | Kết quả Test của chính cấu hình đã khóa trên Validated Silver |
| `stage2/<model>.json` | Chỉ số, dự đoán và mã băm nguồn của từng extractor |

Đoạn lệnh dưới đây kiểm tra tất cả file GĐ2 dùng cùng lock và hiển thị kết quả theo phần trăm. MRR giữ thang 0–1.

```powershell
$hash = (Get-FileHash "$run/stage1/lock.json" -Algorithm SHA256).Hash.ToLowerInvariant()
Get-ChildItem "$run/stage2/*.json" | ForEach-Object {
    $r = Get-Content $_.FullName -Raw | ConvertFrom-Json
    if ($r.lock_sha256 -ne $hash) { throw "Khác lock ở $($_.Name)" }
    [pscustomobject]@{
        Model = $r.extractor
        Queries = @($r.predictions.PSObject.Properties).Count
        Hit3Pct = [math]::Round(100 * $r.metrics.'hit@3', 2)
        MacroHit3Pct = [math]::Round(100 * $r.metrics.'macro_hit@3', 2)
        MRR = [math]::Round($r.metrics.mrr, 4)
    }
} | Sort-Object Hit3Pct -Descending | Format-Table
```

**Hit@3** đo tỷ lệ bài có hội nghị thật trong ba vị trí đầu. Trên 168 bài, thêm một bài đúng tương đương khoảng 0,60 điểm phần trăm. **MRR** thưởng nhiều hơn cho vị trí cao. **Macro-Hit@3** cho mỗi hội nghị có truy vấn trọng số ngang nhau, hữu ích khi hội nghị lớn chiếm đa số.

Khi kết luận về LLM, so sánh các nguồn Raw với nhau. Validated Silver đã qua rà soát và có thể có thêm evidence. Chênh lệch với nguồn này còn phản ánh khác biệt về xử lý dữ liệu. Runner hiện chưa tự tính p-value hoặc tương quan với F1 của Exp A.

## 6. Xử lý lỗi và tra cứu code

| Dấu hiệu | Cách xử lý |
|---|---|
| `No module named scripts` | Đứng tại thư mục experiments, dùng lệnh `python -m` như trên |
| `least populated class ... 3 members` | Một số hội nghị có ít hơn 5 bài. Có fold validation thiếu hội nghị đó, Macro-Hit@3 chỉ xét các hội nghị có truy vấn trong fold |
| `Split checksum mismatch` hoặc `Validated Silver differs` | Đối chiếu file với manifest đúng phiên bản. Khôi phục bản gốc hoặc tạo split và lock mới nếu dữ liệu đã thay đổi |
| `Require a non-smoke lock` | Kiểm tra đường dẫn lock, chế độ smoke, mã nguồn chung, phiên bản Exp B và split. Chạy lại GĐ1 nếu các nguồn đã thay đổi |
| `incomplete` hoặc `source checksum mismatch` | Chọn rõ các model hoàn chỉnh hoặc kiểm tra lại bản xuất cùng mã SHA-256 |
| GPU hết bộ nhớ | Giảm `--batch-size` xuống 8 hoặc 4, giữ nguyên lưới và dữ liệu |

**Bản đồ code:** [GĐ1](../scripts/conference_recommendation/stage1/run.py) · [GĐ2](../scripts/conference_recommendation/stage2/run.py) · [Dữ liệu và xếp hạng](../scripts/conference_recommendation/common.py) · [Exp B gốc](../data/exp_b/multifacet_v1/ranking/run.py) · [Code cũ](../scripts/conference_recommendation/legacy/).

Các báo cáo BERT, Gated, Facet-First và Query-side cũ mô tả giao thức trước đây. Dùng kết quả trong thư mục lần chạy mới cho báo cáo Multifacet.

Để kiểm thử cả hai phiên bản, cài thêm matplotlib cho phần báo cáo cũ rồi chạy:

```powershell
python -m unittest discover -s tests -p "test_conference*.py"
```
