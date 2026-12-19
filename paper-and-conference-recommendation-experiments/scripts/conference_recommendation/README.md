# Khuyến nghị hội nghị với Exp B multifacet_v1

[Hướng dẫn chạy hai giai đoạn, kiểm tra dữ liệu và đọc kết quả](../../docs/CONFERENCE_GUIDE.md)

Chạy lệnh tại thư mục paper-and-conference-recommendation-experiments. Dùng Python 3.11+ với NumPy và scikit-learn. Hai encoder dense dùng thêm torch, sentence-transformers, transformers và adapters theo môi trường [Exp B](../../data/exp_b/multifacet_v1/README.md).

## Giai đoạn 1

```powershell
python -m scripts.conference_recommendation.stage1.run --model tfidf --smoke
python -m scripts.conference_recommendation.stage1.run --model all
```

Lệnh đầu dùng lưới rút gọn để kiểm tra trên toàn bộ split và ghi riêng vào smoke/. Lệnh sau dùng đủ 3 encoder. Chạy riêng một encoder bằng --model tfidf, --model sentence-bert hoặc --model specter2. Khi so sánh từng lần chạy, đặt --output khác nhau để tránh thay thế lock và kết quả cũ. Lock của một lần chạy chỉ xét các encoder được chỉ định trong lần đó.

- Split temporal_2015_2016_2019_clean_validated_silver_v1 có 602 Train, 168 Test và 30 hội nghị. Kiểm tra SHA-256 và nội dung trước khi tính điểm. Nguồn chính là data/shared_facets/validated_silver/validated_silver.jsonl. Giữ 34 bài NEEDS_REVIEW như split đã chốt.
- Dùng load_papers và load_facets của Exp B để lấy Title + Abstract, nội dung facet và bằng chứng. TF-IDF học từ sáu trường trên các bài tham chiếu của từng fold. Sentence-BERT (all-mpnet-base-v2) và SPECTER2 (base + adapter, CLS) dùng encode_vectors của Exp B. Cache dense theo nội dung.
- BO1 dùng điểm Full-text. BO2 trung bình đều năm facet. BO3 tối ưu trọng số. BO4 trộn alpha × Full-text với (1 − alpha) × điểm facet. Thiếu một facet ở một trong hai bài thì riêng kênh đó dùng điểm Full-text. BO3 và BO4 tìm trọng số độc lập trên 1.001 bộ bước 0,1. BO4 thử alpha từ 0 đến 1 bước 0,1. BF dành cho truy vấn có facet mục tiêu nên không thuộc bài toán hội nghị tổng thể.
- Mỗi cấu hình tính điểm bài báo rồi thử sum_knn, temp_softmax, prior_norm và per_venue_top_m. K từ 5 đến 30 bước 5, tau thuộc 0,02 / 0,05 / 0,1 / 0,2, số mũ prior 0,5 hoặc 1, m từ 1 đến 3. Mỗi encoder có 12.014 cấu hình BO × 81 cấu hình tổng hợp trước khi chọn 16 dòng báo cáo.
- Chọn theo trung bình Hit@3 trên 5 fold phân tầng của Train, seed 42. Hòa điểm xét MRR, Macro-Hit@3 rồi ưu tiên trọng số gần đều. Hội nghị chỉ có 3 hoặc 4 bài không thể xuất hiện ở mọi fold validation. Macro-Hit@3 lấy trung bình trên hội nghị có truy vấn trong fold. Mỗi tập tham chiếu phải đủ 30 hội nghị.
- Lưu cấu hình tốt nhất có dùng facet trước khi đánh giá Test. BO1 và BO4 có alpha = 1 chỉ dùng để so sánh, không được đưa sang GĐ2.

Kết quả trong results/conference_multifacet_v1/stage1/ gồm cv_<model>.json, lock.json, test_<model>.json, reference.json và summary.csv. Mỗi dòng CSV là phương án tốt nhất theo CV trong từng cặp BO và phép tổng hợp. Với --model all có 48 dòng. reference.json là kết quả Test của cấu hình chuyển sang GĐ2. Điểm ở thang 0–1.

## Giai đoạn 2

```powershell
python -m scripts.conference_recommendation.stage2.run --extractors Gemma9B Llama8B Qwen14B Qwen4B
python -m scripts.conference_recommendation.stage2.run
```

Lệnh đầu chỉ chạy bốn model đã đủ. Lệnh thứ hai yêu cầu đủ năm model. Dùng --lock để chỉ định lock.json ngoài thư mục mặc định và --output để đổi thư mục kết quả. Chương trình kiểm tra manifest và SHA-256, từ chối nguồn partial hoặc lock chạy thử. Hoàn tất Qwen8B và cập nhật data/shared_facets/manifest.json trước khi chạy đủ năm.

Với từng model, đọc papers_facets.jsonl cho cả Train và Test. Giữ nguyên cấu hình xếp hạng, không tuning lại. Lưu chỉ số và thứ hạng từng bài trong stage2/<model>.json. Nguồn Raw có thể thiếu evidence mà Validated Silver có. So sánh ảnh hưởng của extractor giữa các nguồn Raw với nhau.

## Phiên bản cũ

Toàn bộ 26 tệp cũ ở legacy/. Các đường dẫn trong báo cáo lịch sử có thể vẫn nhắc tới cấu trúc cũ. Gated, Facet-First, các thí nghiệm chẩn đoán và Query-side cũ không tham gia lựa chọn BO1–BO4 mới.

```powershell
python -m scripts.conference_recommendation.legacy.run_experiments --help
python -m unittest discover -s tests -p "test_conference*.py"
```

Kiểm thử báo cáo cũ cần thêm matplotlib.
