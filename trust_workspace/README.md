# Data Trust Workspace

Bản dùng chung cho nhóm Big Data. Một phiên bản nhận CSV, TSV, Parquet, Excel (.xlsx), JSON, JSONL và ZIP chứa nhiều định dạng. Mỗi lần chấm có tập bằng chứng, điểm theo bảng, điểm dataset, độ bao phủ và lý do bị trừ.

## Chạy bằng Docker

Từ thư mục gốc của repo:

```powershell
docker compose -f trust_workspace/compose.yaml up --build -d
```

Mở [workspace local](http://localhost:8080). Web và một worker dùng chung volume riêng của dự án Compose `data-trust-workspace`. Worker chạy DuckDB, trạng thái ứng dụng local nằm trong SQLite. Lệnh dừng giữ dữ liệu:

```powershell
docker compose -f trust_workspace/compose.yaml down
```

Để kiểm tra đúng engine trong image:

```powershell
docker compose -f trust_workspace/compose.yaml run --rm --no-deps -e TEST_ENGINE=duckdb web -m unittest discover -v
```

Nếu máy chưa có Docker, có thể dùng Python 3.11 trở lên với Tornado. Trong hai terminal cùng mở ở `trust_workspace`, đặt `$env:PROFILE_ENGINE='sqlite'`. Chạy `python server.py` ở terminal thứ nhất và `python worker.py` ở terminal thứ hai. Cài `tornado==6.5.4` nếu thiếu. Cài thêm `duckdb==1.4.3` trên Python tương thích rồi đặt `PROFILE_ENGINE=duckdb` để kiểm tra engine sản xuất. Hai engine đọc dữ liệu mã định danh dưới dạng text để giữ số 0 đầu. Engine thực tế được ghi vào report.

## Dùng hệ thống

1. Chọn **Phiên bản mới**, đặt tên dataset, chọn **Lĩnh vực** và các bảng hoặc một ZIP, rồi bấm **Tải lên và phân tích**. Nếu chọn **Khác**, nhập mô tả lĩnh vực. Dùng cùng tên dataset cho các phiên bản cần so sánh. Tệp có tên riêng biệt, ở gốc ZIP; định dạng văn bản cần UTF-8. Mặc định backend tối đa 10 GiB/tệp, 50 GiB tổng, 64 bảng và 256 cột/bảng. JSON object lồng được tách thành cột; mảng giữ dưới dạng JSON text. Upload dở có thể chọn lại bộ tệp để tiếp tục các tệp chưa hoàn tất. Giới hạn backend không đảm bảo proxy/browser/runtime Cloud có thể nhận toàn bộ kích thước tối đa.
2. Xem **Metadata**: schema, kiểu gợi ý từ mẫu, số dòng, số thiếu, số giá trị phân biệt, dòng trùng, SHA-256 và quan hệ đã đo. Các quy tắc Olist nhận dạng theo tên CSV chuẩn. Với bảng khác, hệ thống tìm ứng viên liên bảng qua cột cùng tên kết thúc bằng `_id`, có giá trị lặp ở bảng con và duy nhất ở bảng cha. Người dùng xác nhận trước khi đưa vào điểm. Lần chạy đầu có thể cần vài phút với bộ Olist đầy đủ.
3. Trong **Đánh giá**, hệ thống dùng lĩnh vực đã lưu để hiển thị trọng số và điểm tự động. Dùng **Sửa dữ liệu đầu vào** để đổi lĩnh vực hoặc bổ sung cho phiên bản cũ chưa được chấm. Chọn mức 0, 25, 50, 75 hoặc 100 theo mô tả của từng nhãn. Hai kiểm tra GCS (uniform access và quyền công khai trực tiếp qua IAM) có mức 0 hoặc 100. Chọn **Chưa đánh giá** khi thiếu bằng chứng. Điểm lẻ đã lưu từ phiên bản cũ vẫn hiển thị khi mở lại đánh giá. Có thể xác nhận khóa chính từng bảng để áp dụng điều kiện chặn. Xem [tài liệu domain và trọng số](../docs/domain%20profiles%20and%20weights.md) để đọc rationale.
4. Bấm **Lưu đánh giá và tính điểm**. Có thể lưu khi còn thiếu điểm và bổ sung sau. Dùng **Lịch sử** để xem và tải kết quả cũ. **Chạy lại profiling** đo lại dữ liệu, còn chấm lại từ biểu mẫu tái sử dụng profile. Lỗi job hiển thị trên phiên bản. Giao diện lưu tối đa 100 lần chạy thành công gần nhất mỗi phiên bản, tệp kết quả vẫn nằm trong kho.
5. Kết quả có thay đổi so với lần trước khi cấu hình tương thích. Hệ thống cảnh báo khi điểm giảm từ 5 điểm cùng độ bao phủ hoặc độ bao phủ giảm từ 10 điểm phần trăm. Đây là ngưỡng thử nghiệm.

## Định dạng và nguồn đối chiếu

Trong **Metadata → Hiệu năng profiling**, xem thời gian tải từ trình duyệt của lượt upload hiện tại nếu có, thời gian các bước trong worker, RAM và dung lượng tạm cao nhất quan sát được. Worker lấy mẫu tài nguyên mỗi 250 ms. Báo cáo chấm điểm ghi riêng thời gian đọc profile và tính điểm. Khi có profile trước của cùng dataset, worker có thể dùng lại thống kê riêng của bảng có cùng tệp, checksum, tên bảng, sheet, kiểu đọc và bộ xử lý. Quan hệ giữa các bảng và bằng chứng nguồn được đo lại.

Để thử chế độ trung gian Parquet cho JSON/JSONL với DuckDB trên Docker, đặt biến `JSON_TABLE_FORMAT=parquet` trước khi khởi động worker. So sánh thời gian chuẩn hóa, profiling và dung lượng tạm trên cùng bộ dữ liệu. Chế độ mặc định dùng CSV. Khi có link nguồn và khóa đối chiếu nội dung, worker vẫn dùng CSV cho JSON/JSONL để giữ luồng đối chiếu hiện có.

Tệp ZIP chứa bảng ở cấp gốc. Với Excel, nhập tên các sheet cần phân tích, mỗi tên một dòng, hoặc để trống để đọc tất cả. Mỗi sheet thành một bảng; checksum là checksum của workbook. Với JSON, dùng mảng object hoặc khai báo tên trường cấp gốc chứa mảng. JSON/JSONL flatten object lồng thành cột dạng `address.city`; array giữ nguyên dạng JSON text nên profiler không đo riêng từng phần tử array. JSONL cho phép dòng có tập cột khác nhau; mỗi dòng phải là JSON object hợp lệ. Giới hạn JSON dạng mảng mặc định là 128 MiB; bảng lớn nên dùng JSONL. TSV và các mã có số 0 đầu được giữ dạng text. Parquet yêu cầu DuckDB và hiện chỉ hỗ trợ cột vô hướng; Excel yêu cầu openpyxl và defusedxml trong image. Xem [luồng xử lý dữ liệu đầu vào](../docs/luồng%20xử%20lý%20dữ%20liệu%20đầu%20vào.md) để biết điều kiện và giới hạn chi tiết.

Link HTTPS là tùy chọn. Kaggle connector đọc metadata rồi tải bản tham chiếu khi xác định được phiên bản. Với URL tải trực tiếp, worker chỉ gọi hostname chính xác trong biến môi trường SOURCE_HOSTS (mặc định raw.githubusercontent.com). Chỉ thêm máy chủ công khai do quản trị viên tin cậy. Nếu đã cung cấp link mà worker chưa đối chiếu được, phép kiểm tra nguồn sẽ còn thiếu cho đến khi lấy được bản tham chiếu hoặc nhập checksum đối chiếu cho các bảng. Kết quả nguồn và thời điểm kiểm tra lưu trong profile của lần chạy.

SHA-256 tự động đối chiếu tệp có tên tương ứng. Khi cùng tên gốc nhưng khác định dạng, nhập tên một cột khóa duy nhất, không trống, để so các cột và giá trị dạng chuỗi độc lập thứ tự dòng/cột. Kết quả tương đương cấp bảng hiển thị riêng với kết quả checksum. Không tự quy đổi đơn vị, múi giờ hoặc độ chính xác số. Trang kết quả có điểm và độ bao phủ riêng cho các kiểm tra tự động cùng với điểm tổng có khai báo.

## Cách đọc điểm

Với domain **Khác**, phần điểm tự động chiếm **55%**, phần người dùng chiếm **45%** theo baseline hiện tại. Tỷ lệ này thay đổi theo domain và được hiển thị sau khi chọn. Trọng số từng tiêu chí được chia đều cho các nhãn metadata áp dụng. Nếu nhãn tự động được kiểm tra ở nhiều bảng, các bảng áp dụng chia đều phần trọng số của nhãn đó. Ví dụ, baseline Khác dành 10% tổng điểm cho Tuân thủ truy cập, gồm 5% cho quyền công khai và 5% cho giấy phép. Các vector domain đầy đủ và lý do chọn nằm trong tài liệu domain.

| Tiêu chí | Trọng số baseline Khác | Phần đánh giá | Metadata hoặc bằng chứng |
|---|---:|---|---|
| Chất lượng | 30% | Tự động | Ô có giá trị, dòng phân biệt, quy tắc miền, khóa Olist và quan hệ đã đo |
| Lineage | 10% | Tự động | Manifest gắn với phiên bản và lần profiling |
| Nguồn gốc | 10% | Tự động | URL nguồn, SHA-256 tệp gốc và kết quả so với nguồn tham chiếu nếu có |
| Độ mới | 10% | Người dùng | Khoảng ngày quan sát được và thời điểm cập nhật nguồn nếu có |
| Bảo mật | 10% | Người dùng | Cấu hình uniform access quan sát được trên GCS |
| Tuân thủ truy cập | 10% | Người dùng | Quyền công khai trực tiếp trên GCS và giấy phép ghi nhận ở nguồn |
| Chủ sở hữu | 5% | Người dùng | Tên hoặc mã đơn vị phát hành từ nguồn, chủ sở hữu và liên hệ được khai báo |
| Tài liệu | 5% | Tự động | Mức bao phủ tên và kiểu gợi ý của cột, tệp Markdown ở gốc ZIP hoặc mô tả nguồn Kaggle |
| Lịch sử sự cố | 10% | Người dùng | Tên bảng liên quan đến sự cố nếu phát hiện được, cùng nhật ký do người dùng đối chiếu |

Hệ thống chỉ hiển thị điểm uy tín khi có đủ kết quả tự động áp dụng và đủ điểm người dùng cho cấu hình đã chọn. Nếu đã nhập URL nguồn, kiểm tra checksum nguồn được tính vào độ bao phủ. Ô điểm người dùng bỏ trống làm giảm độ bao phủ. Điểm 0 được tính là đã đánh giá. Dashboard hiển thị cảnh báo nếu khóa chính đã xác nhận bị thiếu hoặc trùng. Báo cáo cũ vẫn mở được trong **Lịch sử** theo mô hình tại thời điểm chấm. Chạy lại profiling trên ZIP đã nộp để thu thập metadata tệp Markdown nếu profile cũ được tạo trước khi hỗ trợ trường này.

## Google Cloud

Một Cloud Run service phục vụ web/API qua IAP. Trình duyệt gửi dữ liệu trực tiếp lên bucket riêng bằng phiên upload có điều kiện tạo mới. API kiểm tra toàn bộ manifest rồi gọi một Cloud Run Job, một task mỗi lần chạy. Firestore lưu trạng thái, manifest, lịch sử tóm tắt và liên kết đến profile, bằng chứng, report JSON bất biến nằm trên Cloud Storage. Mặc định toàn bộ thành viên được cấp IAP dùng chung workspace và có thể upload, bổ sung bằng chứng, xem mọi dataset của nhóm.

File **deploy.sh** dùng Google Cloud CLI trong Bash/Cloud Shell. Chỉ chạy tại thời điểm nhóm quyết định tạo tài nguyên có tính phí. Mặc định project `bigdata-project-group08`, region `asia-southeast1`. Trước khi chạy, xác nhận vị trí Firestore database mặc định hoặc chọn region phù hợp, quyền triển khai của tài khoản và quyền build/push image của Cloud Build trong project.

```bash
export PROJECT_ID=bigdata-project-group08
export REGION=asia-southeast1
export TEAM_MEMBER='user:THAY_EMAIL_THANH_VIEN'
bash deploy.sh
```

Nhóm dùng Google Group có thể đặt `TEAM_MEMBER=group:EMAIL_NHOM`. Tài khoản ngoài tổ chức có thể cần cấu hình OAuth client ngoài tổ chức cho IAP. Script dùng tài khoản runtime riêng cho web và worker. Bucket dedicated có uniform access, public access prevention và CORS theo đúng URL service. Worker ghi nhận được loại cấu hình nào thì dùng bằng chứng đó. Nếu không đọc được bucket IAM, kiểm tra đó là chưa đánh giá.

Script xác định IAP audience từ project number, region và tên Cloud Run service. Có thể đặt IAP_AUDIENCE nếu triển khai với audience khác đã xác minh.

Kiểm tra bằng hai tài khoản: thành viên truy cập được và người ngoài nhóm bị từ chối. Nộp một bộ CSV nhỏ, xem job kết thúc, tải report và kiểm tra lần chấm thứ hai. Xác nhận ngân sách theo mức sử dụng thực tế. Tham khảo [IAP cho Cloud Run](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run), [signed headers](https://docs.cloud.google.com/iap/docs/signed-headers-howto) và [quyền chạy job có overrides](https://docs.cloud.google.com/run/docs/execute/jobs).

## Kiểm chứng với Olist

Sau khi web và worker đã chạy local, thực hiện từ thư mục `trust_workspace`:

```powershell
python -m unittest -v
python verify_olist.py D:\bigdata\bigdata\data\raw
```

Lệnh thứ hai nộp đủ bảy CSV qua HTTP, chờ worker độc lập xử lý, đối chiếu 1.547.756 dòng, 261.831 dòng trùng của geolocation, kiểm tra 7 kết quả cấp bảng và 9 tiêu chí cấp dataset. Bản thử để trống phần điểm người dùng, nên điểm uy tín chưa được công bố. Tệp nguồn được mở chỉ đọc. Để thử thay đổi có kiểm soát, tạo bản sao CSV với một khóa đơn trùng hoặc một khóa ngoại sai rồi upload phiên bản mới.

## Vận hành và giới hạn

Phạm vi hiện tại là một workspace dùng chung cho một nhóm. Local chỉ mở qua loopback. Backend GCP xác minh IAP JWT và audience cho từng request. Cả hai đường upload giới hạn tên và kích thước, cấm ghi đè và xác nhận manifest. Job sử dụng claim theo giao dịch để tránh chạy trùng cho cùng phiên bản. Sau lỗi worker, chọn chạy lại. Một claim đang chạy quá hai giờ có thể được thay bằng yêu cầu mới. Job GCP có timeout một giờ.

Profiling dùng dung lượng tạm cho CSV và cơ sở dữ liệu phân tích. Khi tăng quy mô vượt bộ mẫu, đo bộ nhớ và dung lượng tạm của worker trước khi nâng giới hạn. Cloud Run dùng filesystem tạm gắn với bộ nhớ instance theo cấu hình mặc định. Các phép kiểm tra IAM chỉ mô tả cấu hình quan sát tại lúc profiling. Lịch sử sự cố, documentation và lineage trước tiếp nhận phụ thuộc chất lượng bằng chứng được khai báo. Phiên bản này triển khai scoring theo quy tắc, chưa huấn luyện mô hình dự đoán từ sự cố thực.

