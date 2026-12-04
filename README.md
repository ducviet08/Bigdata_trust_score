# Enterprise Data Trust Scoring · Trust Portal

**Bản workspace mới cho cả nhóm:** xem [Data Trust Workspace](trust_workspace/README.md) để chạy luồng upload CSV/ZIP, profiling, bổ sung bằng chứng và chấm điểm theo phiên bản. Các mục dưới đây mô tả portal Spark cũ.

Portal React tiếng Việt và FastAPI dùng Spark để đánh giá tài sản theo chín chiều. Kết quả, chính sách và danh mục tài sản nằm trong PostgreSQL trên máy chạy Docker. Google Cloud Storage và catalog do Dataplex công bố qua BigQuery cung cấp bằng chứng cho bản sao Olist. Dữ liệu nghiệp vụ được gắn chỉ đọc.

## Khởi động trên máy nhóm

Cài Docker Desktop với Linux containers. Sao chép mã nguồn và ba CSV Olist vào thư mục `data` bên cạnh `start.ps1`. Dùng các tên `olist_customers_dataset.csv`, `olist_orders_dataset.csv`, `olist_order_items_dataset.csv`. Thư mục dữ liệu và mật khẩu local được loại khỏi Git. Teammate có thể dùng snapshot `catalog-snapshot.json` của nhóm với các tệp có cùng checksum hoặc tự đồng bộ bằng tài khoản được cấp quyền. Mỗi máy mới tạo mật khẩu và volume riêng.

```powershell
.\fetch-taxi.ps1
.\start.ps1
```

Mở [Trust Portal](http://localhost:8501) hoặc [tài liệu API tương tác](http://localhost:8501/docs). Tải Taxi trước khi khởi động để hệ thống tự đăng ký tài sản. Dùng `-OlistDir` với start.ps1 nếu cần gắn thư mục khác. Nếu máy chặn script, chạy `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`. Giữ tệp .local-password cùng volume PostgreSQL hiện tại. Dừng ứng dụng bằng `docker stop datatrustscore-web-1 datatrustscore-db-1`.

## Vận hành

- **Tổng quan** hiển thị kết quả gốc gần nhất theo tài sản và hoạt động gần đây. Kết quả giả lập chỉ xuất hiện trong lịch sử.
- **Tài sản** cho phép tìm, lọc, đăng ký CSV/Parquet và chạy đánh giá. Chọn một tài sản rồi mở từng chiều để xem phép kiểm tra, nguồn, điểm và bằng chứng. Chọn thời điểm trong lịch sử để tải CSV hoặc báo cáo HTML của đúng lần chạy.
- **Dòng dữ liệu** hiển thị liên kết GCS → bảng ngoài trong BigQuery, thời điểm quan sát và các tài sản còn thiếu liên kết. Các cạnh phản ánh quan hệ nguồn vật lý được xác minh trong catalog.
- **Sự cố & cảnh báo** hiển thị sổ sự cố đã cung cấp, suy giảm điểm từ 10 điểm hoặc độ phủ từ 15 điểm, cùng vi phạm nghiêm trọng được xác nhận. So sánh hai lần chấm gốc liên tiếp có cùng chính sách. Thử nghiệm được hiển thị riêng.
- **Chính sách** lưu từng phiên bản trọng số theo lĩnh vực. Nhập chín tỷ lệ phần trăm có tổng bằng 100. Phiên bản mới áp dụng từ lần chấm tiếp theo. Chính sách transport và ecommerce khởi tạo là giả định thử nghiệm.
- **Thử nghiệm** cho phép tạo một bản gốc rồi chèn trùng khóa hoặc thiếu khóa với cùng seed. Trang chi tiết so sánh chính sách của lĩnh vực với chín trọng số bằng nhau trên cùng bộ bằng chứng. Số dòng bị tác động do bộ mô phỏng ghi nhận độc lập với kết quả chấm.

## Đồng bộ và chấm tự động

Máy thực hiện đồng bộ cần Google Cloud CLI, bq và tài khoản có quyền đọc bảng ngoài, liệt kê/đọc metadata object GCS. Quyền đọc bucket và IAM policy cho phép thu thêm bằng chứng bảo mật. Đường dẫn cài đặt của nhóm trên D được nhận diện khi có. Có thể chạy trọn một chu kỳ bằng lệnh sau khi portal đã mở.

```powershell
.\evaluate-catalog.ps1
```

Script đồng bộ metadata, so khớp MD5 của object với dữ liệu cục bộ, ghi snapshot và gọi API chấm tất cả tài sản. Dùng `-Project`, `-Dataset`, `-DataDir` để đổi phạm vi. Nếu chỉ cần cập nhật metadata, chạy `.\sync-catalog.ps1`. Mỗi bảng ngoài hiện cần ánh xạ đến đúng một object trong thư mục dữ liệu. Khi nguồn catalog không truy cập được, chu kỳ dừng với lỗi. Portal vẫn xem được lịch sử. Một lần chấm từ giao diện dùng snapshot đã lưu, kiểm tra SHA-256 trước khi dùng bằng chứng. Số lần đồng bộ do nhóm chủ động trong 25 ngày thử nghiệm.

| Chiều | Bằng chứng được xử lý |
|---|---|
| Quality | Spark đếm trường bắt buộc, khóa trùng và tính hợp lệ theo tài sản. |
| Lineage | URI nguồn và bảng ngoài đích. Có thể bổ sung số bước biến đổi đã kiểm chứng. |
| Provenance | Nhận diện nguồn qua catalog và checksum của tệp. Xác thực danh tính nhà cung cấp cần chứng cứ riêng. |
| Freshness | Thời điểm cập nhật nghiệp vụ và SLA do nguồn cung cấp. |
| Security | Cấu hình uniform bucket-level access của bucket nguồn. Vi phạm nghiêm trọng cần xác nhận. |
| Access | Kiểm tra quyền gán trực tiếp cho hai principal công khai trên bucket. Quyền kế thừa nằm ngoài phép kiểm tra này. |
| Ownership | Nhãn owner và steward trên bảng BigQuery hoặc bản ghi quản trị có tham chiếu. |
| Documentation | Mô tả bảng và tỷ lệ cột có mô tả trong schema. |
| Incident | Sổ sự cố có xác nhận phạm vi, thời gian phát sinh, thời gian biết và mức độ nghiêm trọng. |

Kết quả phân biệt phép kiểm tra có bằng chứng nhưng thất bại với phép kiểm tra thiếu bằng chứng bằng trường coverage. Ví dụ, schema có 10 cột và cả 10 thiếu mô tả cho phép kết luận tỷ lệ tài liệu hóa bằng 0%, với đầy đủ bằng chứng cho phép kiểm tra đó. Các phép kiểm tra IAM/bucket hết hạn sau 24 giờ. Mốc này là giả định cho thử nghiệm. Bấm đồng bộ lại để thu bằng chứng mới.

## Bổ sung bằng chứng quản trị

Đặt tệp `<tên-file-dữ-liệu>.evidence.json` cạnh dữ liệu để tự đọc mỗi lần chấm, hoặc nhập cùng cấu trúc ở ô **Bổ sung bằng chứng**. Dùng mã phép kiểm tra trong policy.yaml. Ví dụ cấu trúc dưới đây cần được thay bằng tham chiếu thật.

```json
{"OWN.owner":{"reference":"sổ phân công của nhóm / bản ghi 12","scope":"DATASET_COPY","observed_at":"2026-11-01T00:00:00Z","passed":1,"total":1}}
```

Các phạm vi hỗ trợ gồm PUBLISHER, DATASET_COPY, PLATFORM. Thêm expires_at cho nguồn có hạn. FRE.update_sla cần source_updated_at, sla_days, lambda. INC.incident_risk cần register_complete, tau_days và incidents gồm occurred_at, known_at, severity, tùy chọn resolved_known_at và resolution_factor. SEC/ACC hỗ trợ confirmed_severe_violation. Mọi quyết định vận hành dựa trên thông tin có tại thời điểm chấm.

## Bộ dữ liệu và giới hạn triển khai

Olist dùng ba bảng thương mại điện tử và kiểm tra khóa ngoại của orders và order_items. NYC Yellow Taxi tháng 1/2024 dùng Parquet công khai của NYC TLC. Tệp thử nghiệm có 2.964.624 dòng. Tổ hợp nhà cung cấp, thời điểm đón/trả và vùng đón/trả là khóa ứng viên dùng đo độ trùng, có thể trùng giữa hai chuyến hợp lệ. Tỷ lệ trùng ở đây cần được diễn giải theo giả định đó. [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)

Triển khai hiện tại dành cho từng máy qua loopback. Người có quyền truy cập local có thể lưu chính sách và chạy đánh giá. Chưa triển khai phân quyền người dùng, máy chủ dùng chung, lưu Bronze/Silver/Gold trên BigQuery hay Cloud Run. Kết quả có thể xuất cho nghiên cứu ML sau này. Sự cố giả lập hỗ trợ kiểm chứng phản ứng của bộ chấm theo quy tắc. Đánh giá trên sự cố doanh nghiệp thực cần sổ sự cố độc lập.

## Kiểm thử

```powershell
python -m unittest -v
docker exec datatrustscore-web-1 python3 smoke.py
```

Kiểm thử tích hợp tạo các lần chấm thật trong PostgreSQL, kiểm tra API, frontend bundle, xuất báo cáo, so sánh trọng số và hai kịch bản gây lỗi. Tệp nguồn Olist và Taxi giữ nguyên.

### Kết quả thực nghiệm ngày 27/11/2026

| Tài sản | Kịch bản | Số dòng | Trust Score | Độ phủ |
|---|---|---:|---:|---:|
| customers | Gốc | 99.441 | 57,00 | 61,8% |
| orders | Gốc | 99.441 | 57,00 | 61,8% |
| order_items | Gốc | 112.650 | 57,00 | 61,8% |
| nyc_yellow_taxi | Gốc | 2.964.624 | 34,91 | 35,0% |
| orders | Trùng khóa | 109.357 | 56,32 | 61,8% |
| orders | Thiếu khóa | 99.441 | 56,70 | 61,8% |

Với seed 19, bộ giả lập tác động 9.916 dòng ở mỗi kịch bản của orders. Cả hai làm điểm giảm và giữ nguyên độ phủ. Ngưỡng cảnh báo giảm 10 điểm không phát cảnh báo suy giảm cho hai sự cố này. Bộ thử nhỏ này kiểm chứng chiều biến động của điểm và cho thấy giới hạn của ngưỡng mặc định. Cần thêm các sự cố có nhãn và nhiều mức độ ảnh hưởng để đánh giá độ nhạy, tính ổn định hoặc tương quan trong vận hành.
