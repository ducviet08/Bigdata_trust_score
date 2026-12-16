# Đặc tả hệ thống Enterprise Data Trust Scoring

**Đặc tả yêu cầu và thiết kế nền · 01/12/2026**

> Tài liệu này giữ lại yêu cầu môn học và rubric. Phần công nghệ/kiến trúc bên dưới là thiết kế nền, không phải hướng dẫn chạy deployment hiện tại. Ứng dụng đang dùng duy nhất là `trust_workspace/`; xem [README Workspace](trust_workspace/README.md) và [sơ đồ kiến trúc hiện tại](docs/sơ%20đồ%20luồng%20kiến%20trúc%20dự%20án.md).

> Profile domain và vector đang đề xuất/triển khai trong Workspace được ghi riêng ở [Domain profiles và trọng số](docs/domain%20profiles%20and%20weights.md). Các tỷ lệ theo domain là baseline của project, không được suy ra như con số bắt buộc từ BCBS 239, HIPAA hay GS1.

## 1. Ý tưởng và phạm vi

Người dùng nộp một bộ dữ liệu gồm nhiều bảng. Hệ thống lưu bản gốc theo phiên bản, tự thu thập metadata và bằng chứng có thể đo, sau đó tạo biểu mẫu hỏi những thông tin còn thiếu. Từ cùng một phiên bản, hệ thống tính và giải thích điểm từng bảng, kiểm tra quan hệ liên bảng, rồi ước tính mức tin cậy của toàn bộ dataset cho mục đích đã chọn.

Bản thử nghiệm hỗ trợ nhiều CSV hoặc một ZIP chứa CSV. Olist là bộ dữ liệu thực nghiệm đầu tiên, với kịch bản phân tích đơn hàng và doanh thu. Hệ thống xử lý khi người dùng gửi dữ liệu hoặc yêu cầu chấm lại. Lưu trữ và xử lý có thể chạy local với Docker, phù hợp khi ngân sách cloud chưa chắc chắn.

## 2. Quy trình người dùng và pipeline

```mermaid
flowchart TD
    A["Tải CSV hoặc ZIP"] --> B["Xác thực và lưu phiên bản"]
    B --> C["Thu thập bằng chứng tự động"]
    C --> D{"Còn thiếu bằng chứng?"}
    D -->|Có| E["Hỏi và lưu khai báo"]
    D -->|Đủ| F["Chạy quy tắc chấm điểm"]
    E --> F
    F --> G["Chấm bảng và kiểm tra liên bảng"]
    G --> H["Tổng hợp điểm dataset"]
    H --> I["Hiển thị điểm, độ bao phủ và lý do"]
    I -->|Bổ sung bằng chứng| F
```

1. **Tiếp nhận.** Chọn tên dataset và mục đích sử dụng. Kiểm tra loại tệp, kích thước, tên bảng trùng và tính hợp lệ của ZIP. Tệp lỗi có thông báo cụ thể. Lưu bản gốc, danh sách bảng, checksum từng tệp và mã phiên bản.
2. **Thu thập.** Worker đọc header, suy ra kiểu, đếm dòng, giá trị thiếu, dòng trùng và kiểm tra các quy tắc đã bật. Worker ghi thời điểm nạp, đầu vào, đầu ra và mã lần chạy. Các gợi ý khóa hoặc quan hệ được đưa vào biểu mẫu để xác nhận trước khi dùng làm quy tắc.
3. **Hỏi bổ sung.** Biểu mẫu điền sẵn bằng chứng đã có và tái sử dụng khai báo còn hiệu lực từ phiên bản trước. Người dùng có thể xác nhận, sửa, đính kèm tham chiếu hoặc chọn chưa có bằng chứng. Một trường dùng chung chỉ hỏi một lần ở cấp dataset.
4. **Tính điểm.** Chốt phiên bản dữ liệu, bộ quy tắc, trọng số và bộ bằng chứng cho lần đánh giá. Chạy các kiểm tra bảng, liên bảng và kiểm soát dùng chung. Cho phép xuất điểm tạm tính khi thiếu bằng chứng.
5. **Công bố và chấm lại.** Trang kết quả hiển thị điểm, độ bao phủ, trạng thái sử dụng, lỗi theo quy tắc và lịch sử. Bổ sung khai báo tạo một lần đánh giá mới cho cùng phiên bản. Thay tệp tạo phiên bản dữ liệu mới.

## 3. Bằng chứng và công thức cho chín tiêu chí

Các tỷ lệ nằm trong khoảng 0–1 và nhân 100 khi quy đổi sang điểm. Với nhiều quy tắc trong một nhóm, lấy trung bình có trọng số theo cấu hình cấp phù hợp. Các mục chưa xác minh góp vào mẫu số độ bao phủ. Các mục có bằng chứng vi phạm nhận điểm 0 hoặc điểm theo tỷ lệ đạt.

Vector trong bảng dưới là baseline chung/khởi đầu của rubric. Trong Workspace hiện tại, ba domain `healthcare`, `finance`, `commerce` có vector riêng, còn `public_data`, `research`, `iot` giữ vector hiện có; `other` dùng baseline chung và bắt buộc mô tả. Xem [Domain profiles và trọng số](docs/domain%20profiles%20and%20weights.md); các tỷ lệ theo domain là đề xuất của project, không do tài liệu tham khảo quy định.

| Tiêu chí và trọng số | Tự thu thập | Người dùng khai báo hoặc xác nhận | Cách tính |
|---|---|---|---|
| Chất lượng · 30% | Schema quan sát, số dòng, tỷ lệ thiếu/trùng, số vi phạm quy tắc | Kiểu kỳ vọng, khóa, cột bắt buộc, miền hợp lệ, ngoại lệ | 30% đầy đủ + 25% hợp lệ + 20% duy nhất + 25% toàn vẹn tham chiếu. Mỗi nhóm tính từ tỷ lệ đạt trên các dòng hoặc khóa áp dụng. |
| Lineage · 10% | Liên kết đầu vào → job → đầu ra do pipeline ghi | Liên kết bắt buộc và bước thực hiện bên ngoài | Tỷ lệ liên kết có đủ định danh đầu vào, đầu ra và lần chạy trên số liên kết bắt buộc. |
| Nguồn gốc · 10% | SHA-256, thuộc tính tệp và kết quả đối chiếu manifest | Đơn vị phát hành, nguồn, snapshot tham chiếu | 40% xác minh nguồn + 30% xác định snapshot + 30% checksum khớp manifest đã xác nhận. |
| Độ mới · 10% | Thời điểm nạp, mốc nghiệp vụ mới nhất và thời điểm batch thực tới | Cột thời gian, loại snapshot, lịch và ngưỡng trễ | Tỷ lệ kỳ đúng hạn trong cửa sổ đo. Lịch cập nhật có thể không áp dụng với snapshot lịch sử. |
| Bảo mật · 10% | Cấu hình hoặc kết quả kiểm tra kho quan sát được | Kiểm soát bắt buộc và bằng chứng ngoài hệ thống | Tỷ lệ có trọng số của kiểm soát đạt trên phần đã kiểm tra, kèm độ bao phủ kiểm soát. |
| Tuân thủ truy cập · 10% | Quyền đọc được hoặc kết quả kiểm thử quyền | Ma trận vai trò, tài nguyên và thao tác kỳ vọng | Tỷ lệ trường hợp quyền thực tế khớp chính sách trên phần đã kiểm tra, gồm cả quyền cho phép và từ chối. |
| Sở hữu · 5% | Kiểm tra đủ trường và hạn rà soát | Người hoặc nhóm phụ trách, liên hệ, ngày xác nhận | 50% owner xác định + 30% kênh liên hệ dùng được + 20% xác nhận còn hiệu lực. |
| Tài liệu · 5% | Đối chiếu tài liệu với schema, phát hiện mục thiếu | Mục đích, mô tả cột, đơn vị, khóa và giới hạn sử dụng | Tỷ lệ mục checklist đạt và khớp phiên bản hiện tại. |
| Lịch sử sự cố · 10% | Cảnh báo, lỗi pipeline, vi phạm nghiêm trọng | Xác nhận tác động, mức độ, trạng thái và sự cố ngoài hệ thống | Trong 90 ngày, lấy tối đa giữa 0 và 100 trừ tổng phạt. Mức nhẹ/vừa/nghiêm trọng tương ứng 5/15/30, nhân 1,5 nếu chưa xử lý. Nhật ký không đủ kỳ mang trạng thái chưa đánh giá. |

Mỗi bằng chứng ghi nguồn, thời điểm, phạm vi, giá trị quan sát và trạng thái xác minh. Với kiểm soát cần xác minh, tự khai báo chỉ trở thành căn cứ đạt khi đáp ứng yêu cầu bằng chứng đã cấu hình. Hệ thống lưu riêng các trạng thái **đạt**, **vi phạm**, **chưa đánh giá** và **không áp dụng**.

## 4. Tổng hợp điểm

- **Điểm bảng.** Tính từ các kiểm tra thuộc bảng và các tiêu chí dùng chung có bằng chứng áp dụng cho bảng. Giao diện ghi rõ tiêu chí nào kế thừa từ dataset. Kiểm tra khóa ngoại xuất hiện ở bảng chứa khóa ngoại và ở phần kết quả liên bảng.
- **Điểm dataset.** Tổng hợp theo từng tiêu chí. Các quy tắc bảng có trọng số theo mục đích sử dụng, các quy tắc liên bảng được đưa vào nhóm toàn vẹn tham chiếu một lần, và các bằng chứng dùng chung được tính một lần. Hồ sơ doanh thu ưu tiên đơn hàng, chi tiết đơn và thanh toán.
- **Công thức.** Mỗi kiểm tra có trọng số hiệu dụng, từ trọng số tiêu chí nhân với tỷ trọng kiểm tra trong tiêu chí đó. Điểm = tổng (trọng số hiệu dụng × điểm kiểm tra) chia tổng trọng số hiệu dụng đã đánh giá. Độ bao phủ = tổng trọng số hiệu dụng đã đánh giá chia tổng trọng số hiệu dụng áp dụng. Nếu chưa có kiểm tra nào được đánh giá, hiển thị chưa có điểm. Trạng thái không áp dụng loại khỏi cả hai mẫu số.
- **Trạng thái sử dụng.** Hiển thị *tạm tính* nếu độ bao phủ dưới 100%. Quy tắc chặn được cấu hình theo mục đích. Ví dụ nếu trùng khóa đơn làm sai kết quả nối doanh thu, hiển thị *chưa đạt cho phân tích doanh thu* dù điểm tổng cao. Kiểm tra chặn chưa xác minh khiến trạng thái sử dụng là *chưa thể kết luận*, trừ khi đã có lỗi chặn xác nhận.
- **Ví dụ.** Điểm hiển thị “82/100 · Bao phủ 88,9% · Tạm tính”. Nếu freshness không áp dụng và lịch sử sự cố chưa đánh giá, tổng trọng số áp dụng là 90 và đã đánh giá là 80. Đây là ví dụ công thức, không phải kết quả đo Olist.

## 5. Kiến trúc và dữ liệu lưu

| Thành phần | Trách nhiệm |
|---|---|
| Giao diện web | Tải tệp, xem tiến độ, xác nhận biểu mẫu, xem điểm bảng và dataset, so sánh các lần đánh giá. |
| API | Quản lý dataset, phiên bản, khai báo, job và kết quả. Kiểm soát quyền truy cập dữ liệu và metadata. |
| Kho dữ liệu gốc | Lưu tệp theo dataset và phiên bản. Bản thử nghiệm dùng volume local. Có thể chuyển sang object storage tương thích S3 khi cần chia sẻ trực tuyến. |
| Worker profiling và kiểm tra | Workspace dùng worker Python riêng, DuckDB cho profiling; SQLite có thể dùng trong local/test. Không còn đường chạy PySpark/Portal trong ứng dụng. |
| Cơ sở dữ liệu metadata | Workspace dùng SQLite local hoặc Firestore trên GCP; dữ liệu file/blob lưu local hoặc Cloud Storage. |

Các thực thể tối thiểu gồm **Dataset**, **DatasetVersion**, **TableAsset**, **ProfilingRun**, **Evidence**, **RuleSetVersion**, **Evaluation**, **CheckResult** và **Incident**. Một lần đánh giá tham chiếu đến phiên bản dữ liệu, phiên bản quy tắc và tập bằng chứng cụ thể. Kết quả của mỗi kiểm tra lưu phạm vi, số bản ghi áp dụng, số vi phạm, điểm, trọng số và lý do.

Các thao tác API tối thiểu gồm tạo phiên bản và tải tệp, xem tiến độ profiling, xem danh sách câu hỏi, lưu câu trả lời, yêu cầu đánh giá và lấy kết quả. Tiến độ đi qua **đã tiếp nhận → đang trích xuất → sẵn sàng đánh giá → đang chấm → có kết quả**, với trạng thái lỗi và cho phép thử lại. Một lần gửi lại cùng yêu cầu không tạo thêm job ngoài ý muốn. Chỉ công bố kết quả khi đã lưu đầy đủ các bản ghi của lần đánh giá.

## 6. Thực nghiệm và tiêu chí nghiệm thu

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Tải đủ bảy bảng Olist | Nhận diện bảy bảng, lưu phiên bản và tạo biểu mẫu đúng phần còn thiếu. |
| Tạo một khóa ngoại mồ côi trong chi tiết đơn | Hiển thị đúng bảng, đúng quy tắc, số vi phạm tăng và điểm chất lượng giảm theo cấu hình. |
| Tạo trùng khóa đơn | Điểm chất lượng giảm và trạng thái sử dụng doanh thu chuyển sang chưa đạt khi quy tắc chặn được bật. |
| Bỏ trống bằng chứng sự cố, rồi bổ sung | Ban đầu hiển thị chưa đánh giá. Lần chấm lại cập nhật độ bao phủ, giữ được lịch sử lần trước. |
| Chấm lại cùng dữ liệu, quy tắc và bằng chứng | Điểm và số vi phạm nhất quán. |
| Chạy ở nhiều quy mô | Ghi số dòng, khối lượng tệp, thời gian, bộ nhớ và cấu hình máy. Nếu so sánh hai engine, dùng cùng quy tắc và đối chiếu kết quả trước khi so hiệu năng. |

Theo dõi suy giảm bằng cách so sánh các lần chạy có cùng profile và bộ quy tắc, đồng thời hiển thị thay đổi độ bao phủ. Có thể đặt ngưỡng cảnh báo ban đầu là giảm 5 điểm và hiệu chỉnh từ thực nghiệm. Khi mở rộng theo đề bài, dùng điểm rule-based làm baseline, so sánh với mô hình học trên các lần chạy đã gán nhãn sự cố nếu đủ dữ liệu. Đánh giá bằng cách đối chiếu điểm trước sự cố với nhãn sự cố tương lai, dùng chia tập theo thời gian để tránh dùng thông tin tương lai trong lúc chấm. Các lỗi gieo có chủ đích được báo cáo riêng với sự cố thực tế.

## 7. Quyết định cần nhóm chốt

Thiết kế này chọn CSV/ZIP, chạy local và profile doanh thu cho bản đầu. Các trọng số, cửa sổ 90 ngày, quy tắc chặn và ngưỡng cảnh báo là giá trị khởi đầu cần kiểm chứng. Nhóm cần xác nhận tiêu chí nào áp dụng cho snapshot Olist, loại bằng chứng được chấp nhận và mức độ chia sẻ trực tuyến cần có trước khi triển khai.

