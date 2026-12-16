# Luồng tiếp nhận và xử lý dữ liệu đầu vào

Tài liệu đối chiếu với mã nguồn Workspace tại thời điểm 16/12/2026. Phạm vi: tệp đi từ giao diện upload đến bước profiling metadata. Đây chưa phải luồng tính điểm trust.

## Tóm tắt kết quả rà soát

- Giao diện hiện chấp nhận tên/đuôi `.csv`, `.tsv`, `.parquet`, `.xlsx`, `.json`, `.jsonl`, `.zip`. ZIP là bao chứa các bảng có đuôi hỗ trợ, không phải parser dữ liệu riêng.
- Mặc định mã hiện tại giới hạn 64 bảng, 256 cột/bảng, 10 GiB/tệp, 50 GiB tổng. `formats.py` giới hạn JSON array ở 128 MiB. UI hiện chỉ nêu 64 bảng/10 GiB/50 GiB; nên kiểm tra giới hạn tầng upload/proxy và cấu hình Cloud Run trước khi xem con số là cam kết vận hành tuyệt đối.
- JSON/JSONL hiện được chuyển tuần tự thành CSV trung gian, rồi DuckDB (production) hoặc SQLite (test) tính profile. Tệp raw bất biến vẫn được giữ và SHA-256 tính trên tệp nguồn.
- JSON object lồng hiện được làm phẳng thành cột đường dẫn như `address.province`. Mảng JSON được giữ nguyên trong một cột dưới dạng JSON text, không bung thành nhiều dòng. Tối đa sâu 32 cấp, tối đa 128 ký tự tên cột, 256 cột sau flatten; một giá trị text sau serialize tối đa 4 MiB.
- Parquet chỉ hỗ trợ cột vô hướng trong profiler hiện tại. `STRUCT`, `LIST`, `MAP`, `ARRAY`, `BLOB`, `UNION` bị từ chối. Vì vậy câu “hỗ trợ Parquet” không có nghĩa mọi schema Parquet đều đọc được.

## Luồng từng bước

1. **Chọn tệp và tùy chọn:** `static/index.html` + `static/app.js` cho người dùng chọn dataset, tệp, tên sheet Excel hoặc trường chứa mảng JSON.
2. **Tạo manifest:** trình duyệt gửi API danh sách tên/kích thước và metadata phiên bản. API `server.py`/`workflow.py` xác thực extension, tên, số bảng và kích thước trước khi cấp upload.
3. **Upload raw:** trình duyệt gửi từng tệp vào storage. Local dùng storage của ứng dụng; GCP dùng object storage theo cấu hình deploy. Tệp gốc được lưu nguyên trạng theo version, không sửa trực tiếp.
4. **Worker giải nén ZIP:** `profiling.expand` chỉ nhận tệp bảng ở cấp gốc ZIP, chặn tên/đuôi không hợp lệ, trùng tên và vượt hạn mức. Tệp `.md` gốc ZIP được ghi nhận làm tài liệu.
5. **Chuẩn bị định dạng:** `formats.prepare` chuyển JSON, JSONL, TSV/Excel và một số đường Parquet thành CSV tạm; CSV/native Parquet được đưa thẳng vào profiler. Sheet Excel thành từng bảng.
6. **Đọc JSON/JSONL:** `formats.json_rows` đọc UTF-8. JSONL là một object hợp lệ mỗi dòng; JSON thường phải là mảng object (hoặc khai báo trường cấp gốc đang chứa mảng). Parser quét hai lượt: lượt một tạo hợp schema; lượt hai xuất mỗi record thành đúng một dòng CSV. JSON thường được nạp trong bộ nhớ và giới hạn 128 MiB; JSONL đọc theo dòng nên không cần giữ cả tệp trong RAM.
7. **Flatten object:** object con được duyệt đệ quy; mỗi lá là một cột, ví dụ `address.city`. Trường bị thiếu ở một record để trống/null. Dấu `.` và `\` trong tên khóa được escape để hạn chế nhập nhằng. Array giữ nguyên JSON compact trong một ô. Cách giữ array không mất record và không nhân dòng; đổi lại profiler chỉ thấy array như chuỗi, không đo từng phần tử bên trong.
8. **Profiling:** `profiling.profile` dùng DuckDB mặc định để tạo bảng phân tích trên filesystem tạm; đọc CSV với kiểu text để bảo toàn mã định danh/số 0 đầu. Sau đó đếm số dòng, schema, missing, unique, min/max, dòng trùng và một số quy tắc/quan hệ nhận biết được.
9. **Lưu kết quả:** profile JSON, metadata version và trạng thái được lưu. UI hiển thị metadata/lỗi. Tính điểm domain xảy ra ở luồng đánh giá khác.

## Hiện trạng và mức hoàn thiện hỗ trợ

### Cách hiểu phần trăm

Đây là **mức độ đã kiểm chứng trong repo**, không phải độ chính xác dữ liệu hay cam kết production. Mỗi định dạng được chấm theo bốn cổng bằng chứng, mỗi cổng 25%: (1) có đường xử lý trong code; (2) có test tự động đại diện; (3) đã chạy trên dữ liệu thật/quy mô đáng kể; (4) đã xác minh end-to-end trên GCP với revision hiện tại. Không có bằng chứng thì không cộng điểm.

| Định dạng | Đã làm trong code | Test tự động | Dữ liệu thật/quy mô đáng kể | GCP end-to-end | Mức đã kiểm chứng |
|---|---|---|---|---|---:|
| CSV | Có | Có, qua profile/workflow test | Chưa xác minh trong đợt này | Chưa xác minh | **50%** |
| TSV | Có | Có, test đọc TSV và đối chiếu nguồn | Chưa xác minh trong đợt này | Chưa xác minh | **50%** |
| Parquet scalar | Có, DuckDB | Có, test Parquet vô hướng | Chưa xác minh trong đợt này | Chưa xác minh | **50%** |
| Excel `.xlsx` | Có, `openpyxl` | Có, test chọn sheet | Chưa xác minh trong đợt này | Chưa xác minh | **50%** |
| JSON | Có, mảng object + trường chứa mảng | Có, JSON array/profile test | Chưa xác minh; tối đa 128 MiB | Chưa xác minh | **50%** |
| JSONL/NDJSON | Có, gồm flatten object và giữ array dạng JSON text | Có, test nested object/array/field thiếu | **Có: `mongo_population.jsonl`, 100.000 dòng qua DuckDB local** | Chưa xác minh | **75%** |
| ZIP | Có, bao các bảng hỗ trợ ở root | Có, test worker/API local end-to-end | Chưa xác minh tập lớn | Chưa xác minh | **50%** |

Trung bình của sáu định dạng bảng trực tiếp (không tính ZIP vì ZIP chỉ là bao chứa) là **khoảng 54% mức xác minh**. Không có nghĩa 46% parser chưa được viết: code và test đại diện đã có, nhưng thiếu benchmark dữ liệu lớn và xác nhận GCP cho các loại này. Riêng JSONL đã có thêm bằng chứng dữ liệu 100k local nên đạt cổng thứ ba. Hiện chưa thể kết luận hệ thống đã sẵn sàng production hoặc đạt giới hạn dung lượng UI quảng bá.

### Đã hoàn thiện được gì

- Có luồng chung từ kiểm tra manifest/extension → upload raw bất biến theo version → giải nén ZIP/chuẩn hóa → profiling → lưu profile và checksum nguồn.
- CSV/TSV được profile dạng text, giữ mã có số 0 đầu; Parquet scalar đọc bằng DuckDB; `.xlsx` hỗ trợ chọn/tách sheet.
- JSON/JSONL object lồng được flatten thành cột đường dẫn; schema hợp nhất giữa các dòng; field không xuất hiện được để missing. Array giữ thành JSON text trong một ô, không tự bung thành nhiều record.
- Parser JSONL mới đã chạy trên tệp 100k: **100.000 rows, 18 columns, 0 duplicate rows**. Tệp nguồn được mount read-only; không lưu giá trị cá nhân vào fixture/tài liệu.
- Test tự động hiện có cho CSV/workflow, TSV, Parquet scalar, Excel sheet, JSON/JSONL và ZIP. Cả suite DuckDB và SQLite đã pass 18/18 ở lần xác minh này.

### Còn thiếu để coi là hoàn thiện

1. Deploy bản code mới lên GCP và xác minh cùng một luồng upload → Cloud Run Job → profile; lưu revision/execution ID cùng row/column counts, không lưu nội dung bản ghi.
2. Kiểm thử biên cho encoding, header/quote, JSONL hỏng giữa file, kiểu dữ liệu thay đổi, tên cột va chạm, giới hạn 32 cấp/128 ký tự/256 cột/4 MiB, file hỏng và ZIP traversal/zip bomb.
3. Benchmark thời gian, bộ nhớ và temporary disk trên worker. 100k rows chỉ chứng minh một trường hợp, không chứng minh 10 GiB/tệp hay 50 GiB tổng.
4. Array hiện chỉ được profile như một chuỗi JSON; muốn tính chất lượng từng phần tử cần thiết kế child table có parent key hoặc nested profiler. Không nên explode mặc định vì nó đổi số dòng/ngữ nghĩa.
5. Kiểm tra giới hạn thực tế trên browser/resumable upload, API, Cloud Run, bucket và temporary disk; backend limit tự nó không chứng minh toàn pipeline chịu được kích thước tối đa.
6. Nếu nghiệp vụ cần, bổ sung riêng `.xls`/`.xlsb`, Parquet nested, gzip/encoding khác hoặc profiling array. Hiện không nên quảng bá các phần chưa có parser/kiểm thử.

## Chi tiết bộ xử lý theo định dạng

| Định dạng | Mã hiện tại làm gì | Điều kiện/hạn chế cần công khai |
|---|---|---|
| CSV | Đọc trực tiếp bằng DuckDB hoặc CSV reader SQLite | UTF-8, header duy nhất/không trống; dấu phân cách dấu phẩy; phải đúng cấu trúc quote |
| TSV | DuckDB đọc với tab hoặc chuyển sang CSV | UTF-8; header tuân theo kiểm tra chung |
| Parquet | DuckDB đọc trực tiếp; môi trường test SQLite có thể chuyển đổi | Cần DuckDB trong worker và hiện chỉ cho phép cột vô hướng; nested/complex/binary bị từ chối |
| Excel `.xlsx` | `openpyxl` đọc read-only; mỗi sheet được chọn là một bảng | Không khẳng định hỗ trợ `.xls`/`.xlsb`; kiểm soát số mục và dung lượng giải nén workbook |
| JSON | Đọc mảng object; có thể chọn tên trường gốc chứa mảng | Toàn bộ document nạp vào RAM; mặc định tối đa 128 MiB; object lồng flatten, array JSON text |
| JSONL/NDJSON | Mỗi dòng là một object; hỗ trợ các record có field khác nhau | UTF-8; mỗi dòng phải là JSON hoàn chỉnh; flatten object và serialize array như trên |
| ZIP | Giải nén các bảng hỗ trợ ở root ZIP | Không hỗ trợ đường dẫn thư mục con; bảng trùng tên không được phép; hạn mức nén/giải nén áp dụng |

Do đó, giao diện đúng khi nói các **đuôi/nhóm định dạng** này được tiếp nhận, nhưng cần mô tả các điều kiện ở trên. Hỗ trợ extension không đảm bảo mọi biến thể encoding, schema nested hoặc tệp lớn đều dùng được. Upload phân mảnh tiếp tục được cung cấp bởi luồng upload riêng; nó không làm thay đổi giới hạn parser/profiler.

## Vì sao JSONL `mongo_population.jsonl` trước đây lỗi?

Phiên bản code trước đây chủ động từ chối mọi field có giá trị `dict` hoặc `list` và trả “chỉ hỗ trợ giá trị phẳng/vô hướng”. Đây là điều kiện do parser CSV staging tự đặt ra; không phải lỗi cú pháp JSONL. Một record hợp lệ có thể chứa object lồng nhau theo chuẩn JSON Lines.

Rà soát tệp nguồn chỉ đọc, không lưu giá trị cá nhân vào tài liệu:

- 100.000 record; top-level keys: `_id`, `full_name`, `date_of_birth`, `gender`, `address`, `record_type`, `license`.
- `address` có `province`, `district`, `street` ở cả 100.000 record.
- `license`, `passport`, `temporary_residence` là object tùy record, xuất hiện lần lượt 24.795, 29.642, 24.902 lần.
- Không phát hiện array. Dòng dài nhất 571 byte.
- Schema sau flatten có 18 cột: 5 field gốc scalar (`_id`, `full_name`, `date_of_birth`, `gender`, `record_type`) + 3 cột `address.*` + 4 `license.*` + 3 `passport.*` + 3 `temporary_residence.*`. Field nhóm giấy tờ không có ở record khác sẽ là missing.
- Sau cập nhật parser, số record mục tiêu vẫn là 100.000. Không bung object thành nhiều dòng. Profile giữ nguyên checksum của JSONL gốc.

`mongo_population.jsonl` có thông tin định danh cá nhân nhạy cảm. Không đưa raw data hoặc các giá trị cụ thể vào git, screenshot, log hay test fixture. Chỉ upload nếu nhóm có quyền sử dụng, đã đánh giá căn cứ xử lý và kiểm soát quyền truy cập; dùng sample tổng hợp dưới đây để demo.

## Sample và kết quả mong đợi

Sample tổng hợp, không lấy từ dữ liệu cá nhân: [jsonl_nested_demo.jsonl](../trust_workspace/samples/jsonl_nested_demo.jsonl). Cách chạy local trong thư mục `trust_workspace`:

```powershell
python -m unittest -v
```

Hoặc upload file qua giao diện đang chạy. Kết quả profiling mong đợi: 3 dòng, 5 cột (`record_id`, `name`, `address.province`, `address.district`, `licenses`). Hai địa chỉ có district; record thứ 3 thiếu district. Cột `licenses` giữ lần lượt `[ {"type":"A1","valid":true}, {"type":"B2","valid":false} ]`, `[]`, và missing. Tên/schema sẽ được chuẩn hóa theo nội dung chính xác của sample; không có record bị nhân bản.

## Cơ sở thiết kế và so sánh công cụ lớn

Các hệ phân tích thường giữ kiểu nested khi storage/query engine hỗ trợ nó: DuckDB đọc NDJSON và ánh xạ cấu trúc thành `STRUCT`/`LIST`; BigQuery nhận nested/repeated JSON; Spark đọc JSONL và suy luận schema nested. BigQuery yêu cầu flatten hoặc `UNNEST` khi xuất nested/repeated data sang CSV. Điều này cho thấy từ chối mọi nested field là hạn chế của pipeline CSV trung gian hiện tại, không phải bản chất của JSONL. Với profiler hiện dùng bảng phẳng, flatten object + giữ array trong JSON text là lựa chọn tương thích, tránh nhân bản record và tránh vứt bỏ array. Muốn đo chất lượng phần tử array, bước sau nên tạo child table có parent key hoặc triển khai nested profiler, thay vì bung array ngầm.

- [DuckDB: Loading JSON](https://duckdb.org/docs/stable/data/json/loading_json)
- [Google BigQuery: Load JSON data from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-json)
- [Google BigQuery: Export query results](https://docs.cloud.google.com/bigquery/docs/export-file)
- [Apache Spark: JSON Files](https://spark.apache.org/docs/latest/sql-data-sources-json.html)

## Cách xác nhận trước khi nghiệm thu

- Unit test JSON/JSONL: nested object, field vắng/mới, array scalar/object/rỗng, tên cột có `.`/`\\`, cú pháp lỗi, vượt sâu/độ dài/cột.
- Integration test profile: số record đầu ra bằng số object hợp lệ; column names; missing/null; raw SHA vẫn gắn file nguồn; kiểm tra array không làm nở dòng.
- Thử trên DuckDB (production engine) và SQLite (fallback/test engine). Chạy full dataset 100k trong môi trường có giới hạn tài nguyên tương tự worker, ghi duration/memory/temp disk, số rows/columns/hash; tránh log dữ liệu.
- Kiểm tra thực tế giới hạn upload phía browser, Tornado, Cloud Run, bucket/resumable upload và worker. Con số backend không tự chứng minh cả pipeline chịu được kích thước tối đa.
