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

1. Chọn **Phiên bản mới**, đặt tên dataset, chọn các bảng hoặc một ZIP, bấm **Tải lên và phân tích**. Dùng cùng tên dataset cho các phiên bản cần so sánh. Tệp có tên riêng biệt, ở gốc ZIP, UTF-8, dấu phẩy, tối đa 192 MiB/tệp, 640 MiB tổng, 32 bảng và 128 cột/bảng. Upload dở có thể chọn lại bộ tệp để tiếp tục các tệp chưa hoàn tất.
2. Xem **Metadata**: schema, kiểu gợi ý từ mẫu, số dòng, số thiếu, số giá trị phân biệt, dòng trùng, SHA-256 và quan hệ đã đo. Các quy tắc Olist nhận dạng theo tên CSV chuẩn. Với bảng khác, hệ thống tìm ứng viên liên bảng qua cột cùng tên kết thúc bằng `_id`, có giá trị lặp ở bảng con và duy nhất ở bảng cha. Người dùng xác nhận trước khi đưa vào điểm. Lần chạy đầu có thể cần vài phút với bộ Olist đầy đủ.
3. Trong **Bằng chứng**, xác nhận khóa, cột bắt buộc và quy tắc áp dụng. Chọn mục đích sử dụng và trọng số bảng. Điền những bằng chứng còn có thể cung cấp. Kết luận quản trị thủ công phải có tham chiếu. Đối với snapshot lịch sử, chọn chế độ độ mới **Snapshot tĩnh** nếu phù hợp.
4. Bấm **Xác nhận và chấm điểm**. Mở từng bảng hoặc tiêu chí để xem quy tắc, phạm vi, điểm và bằng chứng. Dùng **Lịch sử** để xem và tải kết quả cũ. **Chạy lại profiling** đo lại dữ liệu, còn chấm lại từ biểu mẫu tái sử dụng profile. Lỗi job hiển thị trên phiên bản. Giao diện lưu tối đa 100 lần chạy thành công gần nhất mỗi phiên bản, tệp kết quả vẫn nằm trong kho.
5. Kết quả có thay đổi so với lần trước khi cấu hình tương thích. Hệ thống cảnh báo khi điểm giảm từ 5 điểm cùng độ bao phủ hoặc độ bao phủ giảm từ 10 điểm phần trăm. Đây là ngưỡng thử nghiệm.

## Định dạng và nguồn đối chiếu

Tệp ZIP chứa bảng ở cấp gốc. Với Excel, nhập tên các sheet cần phân tích, mỗi tên một dòng, hoặc để trống để đọc tất cả. Mỗi sheet thành một bảng; checksum là checksum của workbook. Với JSON, dùng mảng object phẳng hoặc nhập tên trường cấp gốc chứa mảng. JSONL cho phép các dòng có tập cột khác nhau. Giới hạn JSON dạng mảng là 16 MiB, bảng lớn nên dùng JSONL. TSV và các mã có số 0 đầu được giữ dạng text. Parquet yêu cầu DuckDB; Excel yêu cầu openpyxl và defusedxml trong image.

Link HTTPS là tùy chọn. Kaggle connector đọc metadata rồi tải bản tham chiếu khi xác định được phiên bản. Với URL tải trực tiếp, worker chỉ gọi hostname chính xác trong biến môi trường SOURCE_HOSTS (mặc định raw.githubusercontent.com). Chỉ thêm máy chủ công khai do quản trị viên tin cậy. Link ngoài danh sách được ghi nhận làm tham chiếu. Link cần đăng nhập hoặc lỗi mạng vẫn cho phép chấm dữ liệu đã nộp. Kết quả nguồn và thời điểm kiểm tra lưu trong profile của lần chạy.

SHA-256 tự động đối chiếu tệp có tên tương ứng. Khi cùng tên gốc nhưng khác định dạng, nhập tên một cột khóa duy nhất, không trống, để so các cột và giá trị dạng chuỗi độc lập thứ tự dòng/cột. Kết quả tương đương cấp bảng hiển thị riêng với kết quả checksum. Không tự quy đổi đơn vị, múi giờ hoặc độ chính xác số. Trang kết quả có điểm và độ bao phủ riêng cho các kiểm tra tự động cùng với điểm tổng có khai báo.

## Cách đọc điểm

| Tiêu chí | Trọng số | Bằng chứng |
|---|---:|---|
| Chất lượng | 30% | Ô bắt buộc, miền hợp lệ, khóa duy nhất, khóa ngoại. Tỷ trọng nội bộ 30/25/20/25. |
| Lineage | 10% | Liên kết phiên bản đầu vào–lần profiling–profile đầu ra và bằng chứng upstream. |
| Nguồn gốc | 10% | Nguồn xác minh, snapshot được định danh, SHA-256 đối chiếu manifest độc lập. |
| Độ mới | 10% | Tỷ lệ kỳ định kỳ đúng hạn từ khai báo. Snapshot tĩnh có thể không áp dụng. |
| Bảo mật | 10% | Bằng chứng rà soát và trạng thái uniform access mà worker đọc được trên GCS. |
| Tuân thủ truy cập | 10% | Kiểm tra chính sách khai báo và quyền công khai trực tiếp trên bucket nếu có quyền đọc IAM. |
| Sở hữu | 5% | Owner, liên hệ, xác nhận trách nhiệm. |
| Tài liệu | 5% | Tham chiếu rà soát tài liệu và schema. |
| Sự cố | 10% | Sổ sự cố đủ 90 ngày. Phạt 5/15/30 theo mức độ, nhân 1,5 cho sự cố đang mở. |

Điểm là trung bình có trọng số trên bằng chứng đã đo. Độ bao phủ là trọng số đã đo chia trọng số áp dụng. Thiếu bằng chứng hiển thị chưa đánh giá. Vi phạm đo được có thể nhận 0 điểm. Báo cáo dataset chỉ tính bằng chứng dùng chung một lần, tổng hợp các kiểm tra cấp bảng theo trọng số đã chọn. Khóa chính vi phạm dẫn đến trạng thái chưa đạt dù điểm khác cao. Kiểu dữ liệu suy ra và quy tắc nhận diện quan hệ mang tính gợi ý. Điểm 100 với độ bao phủ thấp chỉ có nghĩa các phép đo có bằng chứng đạt tối đa.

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

Lệnh thứ hai nộp đủ bảy CSV qua HTTP, chờ worker độc lập xử lý, đối chiếu 1.547.756 dòng, 261.831 dòng trùng của geolocation, kiểm tra 7 điểm bảng và 9 tiêu chí cấp dataset. Bản thử này để trống bằng chứng quản trị. Tệp nguồn được mở chỉ đọc. Để thử thay đổi có kiểm soát, tạo bản sao CSV với một khóa đơn trùng hoặc một khóa ngoại sai rồi upload phiên bản mới.

## Vận hành và giới hạn

Phạm vi hiện tại là một workspace dùng chung cho một nhóm. Local chỉ mở qua loopback. Backend GCP xác minh IAP JWT và audience cho từng request. Cả hai đường upload giới hạn tên và kích thước, cấm ghi đè và xác nhận manifest. Job sử dụng claim theo giao dịch để tránh chạy trùng cho cùng phiên bản. Sau lỗi worker, chọn chạy lại. Một claim đang chạy quá hai giờ có thể được thay bằng yêu cầu mới. Job GCP có timeout một giờ.

Profiling dùng dung lượng tạm cho CSV và cơ sở dữ liệu phân tích. Khi tăng quy mô vượt bộ mẫu, đo bộ nhớ và dung lượng tạm của worker trước khi nâng giới hạn. Cloud Run dùng filesystem tạm gắn với bộ nhớ instance theo cấu hình mặc định. Các phép kiểm tra IAM chỉ mô tả cấu hình quan sát tại lúc profiling. Lịch sử sự cố, documentation và lineage trước tiếp nhận phụ thuộc chất lượng bằng chứng được khai báo. Phiên bản này triển khai scoring theo quy tắc, chưa huấn luyện mô hình dự đoán từ sự cố thực.

