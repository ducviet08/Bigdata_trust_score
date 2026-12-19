# Enterprise Data Trust Scoring

**Nội dung thuyết trình 20 phút · Học phần Big Data · Nhóm 08**

Bám theo mã nguồn Trust Workspace ở commit bf72c55, mô hình chấm điểm v8.0. Mỗi mục có nội dung đưa lên slide và lời dẫn dành cho người trình bày. Thời lượng gồm 17 phút 45 giây trình bày và 2 phút 15 giây demo. Phụ lục dùng khi hỏi đáp.

| Phần | Slide | Thời lượng |
|---|---|---:|
| Bài toán và phạm vi | 1–3 | 2:50 |
| Kiến trúc, xử lý và bằng chứng | 4–7 | 5:35 |
| Mô hình chấm và lịch sử | 8–11 | 5:50 |
| Demo | 12 | 2:15 |
| Kiểm chứng, giới hạn và kết luận | 13–15 | 3:30 |

## 01 · Enterprise Data Trust Scoring · 0:40

**Trên slide**

- Data Trust Workspace
- Đo và giải thích độ tin cậy của dữ liệu theo phiên bản
- Học phần Big Data · Nhóm 08

**Lời dẫn**

Một bộ dữ liệu có thể mở và truy vấn được, nhưng người dùng vẫn cần biết có bao nhiêu khóa lỗi, dữ liệu từ đâu, ai chịu trách nhiệm và có bằng chứng gì về quyền sử dụng. Nhóm xây dựng một nguyên mẫu gom các kết quả đo và bằng chứng đó vào cùng một báo cáo. Phần trình bày đi từ dữ liệu đầu vào đến cách tính điểm, rồi kiểm chứng bằng một lỗi tạo có kiểm soát.

## 02 · Độ tin cậy của dữ liệu gồm những gì? · 1:05

**Trên slide**

- **Chất lượng** · dữ liệu có thiếu, trùng hoặc vi phạm quy tắc không?
- **Nguồn gốc và lineage** · dữ liệu đến từ đâu và đã đi qua lần xử lý nào?
- **Quản trị** · ai phụ trách, dữ liệu được cập nhật và chia sẻ theo điều kiện nào?
- Mỗi kết quả đi kèm **bằng chứng, phạm vi đo và độ bao phủ**.

**Lời dẫn**

Chất lượng là phần có thể kiểm tra trực tiếp trên dữ liệu. Nguồn gốc mô tả xuất xứ và những gì có thể đối chiếu với nguồn tham chiếu. Lineage mô tả liên kết giữa các bước và đầu ra. Trong nguyên mẫu, lineage tự động đi từ manifest của phiên bản tới lần profiling. Các vấn đề quản trị như giấy phép hay lịch sử sự cố cần thêm thông tin ngoài bảng. Điểm tổng là đánh giá dựa trên quy tắc và bằng chứng trong phạm vi đó.

## 03 · Một phiên bản dữ liệu đi qua hệ thống thế nào? · 1:05

**Trên slide**

1. Tạo phiên bản và tải dữ liệu
2. Profiling và đối chiếu nguồn nếu có
3. Xem metadata, chọn lĩnh vực, nhập đánh giá
4. Chấm điểm, xem giải thích và theo dõi lịch sử

**Lời dẫn**

Ví dụ, nhóm tải một bảng khách hàng và một bảng đơn hàng. Sau khi hệ thống nhận đủ tệp, worker thống kê từng bảng và tìm quan hệ có thể kiểm tra. Người dùng xem metadata, xác nhận khóa chính khi phù hợp, chọn lĩnh vực và nhập các mục cần đánh giá. Chạy lại profiling sẽ đo lại dữ liệu. Chấm lại trên biểu mẫu sử dụng profile hiện có, thuận tiện khi chỉ đổi điểm thủ công hoặc lĩnh vực.

## 04 · Kiến trúc local và Google Cloud · 1:30

**Trên slide**

| Thành phần | Docker local | Google Cloud |
|---|---|---|
| Giao diện và API | Web Tornado trên loopback | Cloud Run service và IAP |
| Xử lý | Worker độc lập, DuckDB | Cloud Run Job, DuckDB |
| Trạng thái và lịch sử | SQLite trên volume | Firestore |
| Tệp gốc, profile, report | Volume local | Cloud Storage |

**Sơ đồ đưa lên slide**

~~~mermaid
flowchart LR
    U["Trình duyệt"] -->|"Đăng nhập qua IAP"| A["Web và API"]
    U -->|"Upload theo phần"| S["Cloud Storage"]
    A -->|"Manifest và trạng thái"| F["Firestore"]
    A -->|"Khởi chạy"| J["Cloud Run Job"]
    J -->|"Đọc tệp và ghi kết quả"| S
    J -->|"Cập nhật trạng thái"| F
~~~

**Lời dẫn**

Web nhận thao tác và theo dõi trạng thái. Worker đảm nhiệm giải nén, profiling và chấm điểm tách khỏi vòng đời của request web. Trên cloud, API cấp phiên upload để trình duyệt ghi tệp vào bucket, ghi trạng thái vào Firestore và gọi Cloud Run Job khi đủ đầu vào. Nhóm dùng IAP để cấp quyền truy cập workspace cho thành viên. Hai tài khoản dịch vụ riêng phục vụ web và worker. Cấu hình triển khai trong repo đặt job ở 2 CPU, 4 GiB RAM và thời hạn một giờ.

## 05 · Tiếp nhận và kiểm tra tệp · 1:25

**Trên slide**

- CSV, TSV, Parquet, XLSX, JSON và JSONL. ZIP có thể chứa nhiều định dạng.
- Kiểm tra manifest, tên, kích thước và vị trí tệp trong ZIP.
- Markdown hợp lệ ở cấp gốc ZIP được ghi nhận làm bằng chứng tài liệu.
- Các mức mặc định trong code gồm **10 GiB/tệp, 50 GiB tổng, 64 bảng và 256 cột/bảng**.

**Lời dẫn**

Manifest là danh sách tên và kích thước tệp dự kiến. Bản hiện tại tải theo phần, giúp tiếp tục upload local từ phần đã nhận và sử dụng phiên resumable upload trên cloud. Các bảng trong ZIP phải ở cấp gốc. README.md ở cấp gốc được ghi nhận theo tên. Nếu có README.txt, worker hiện báo định dạng tệp không hỗ trợ. Tải trực tiếp Markdown hoặc TXT cũng bị từ chối. JSON dạng mảng có ngưỡng riêng là 128 MiB và cả JSON lẫn JSONL hiện yêu cầu giá trị vô hướng trong bản ghi. Các ngưỡng trên là giới hạn cấu hình, vì vậy nhóm chỉ dùng số đo thực nghiệm để nói về quy mô đã kiểm chứng.

## 06 · Worker trích xuất metadata như thế nào? · 1:20

**Trên slide**

- Đọc bảng, thống kê số dòng, cột, ô thiếu, giá trị phân biệt và dòng trùng.
- Gợi ý kiểu cột và tìm ứng viên quan hệ giữa bảng.
- Kiểm tra miền giá trị, khóa Olist và toàn vẹn tham chiếu khi có quy tắc.
- DuckDB đọc trực tiếp CSV, TSV, Parquet và có thư mục làm việc cho dữ liệu tạm.

**Lời dẫn**

Hệ thống giữ mã định danh dạng text để các giá trị như 001 giữ số 0 đầu. Kiểu gợi ý được suy ra để hỗ trợ đọc schema. Một ví dụ về quan hệ là hai bảng cùng có person_id, cột ở bảng cha có giá trị duy nhất và cột ở bảng con có giá trị lặp. Khi đo toàn vẹn tham chiếu, hệ thống đếm giá trị con không có giá trị tương ứng ở bảng cha. Các thống kê này là đầu vào của các quy tắc chấm điểm. Bộ nhớ, số luồng và dung lượng tạm ảnh hưởng tới profiling thực tế.

## 07 · Nguồn gốc, checksum và lineage · 1:20

**Trên slide**

| Bằng chứng | Câu hỏi trả lời được |
|---|---|
| URL nguồn | Nguồn nào đã được khai báo? |
| SHA-256 | Tệp có khớp theo byte với bản tham chiếu? |
| Đối chiếu theo khóa | Hai bảng có tương đương qua các giá trị dạng chuỗi? |
| Manifest → lần profiling → profile | Kết quả gắn với phiên bản và lần xử lý nào? |

**Lời dẫn**

SHA-256 tạo dấu vân tay cho nội dung tệp. Nếu có bản tham chiếu phù hợp, cùng checksum cho thấy nội dung khớp theo byte. Với dữ liệu chuyển định dạng, có thể đối chiếu ở cấp bảng bằng khóa duy nhất, không trống, độc lập với thứ tự dòng và cột. Đây là kết quả đối chiếu riêng với checksum. Kaggle cung cấp metadata và có thể cung cấp bản tham chiếu khi xác định được phiên bản tải về. Link là tùy chọn. Nếu đã cung cấp link mà chưa đối chiếu được, mục đối chiếu có thể còn thiếu và ảnh hưởng đến độ bao phủ.

## 08 · Chín tiêu chí của mô hình v8.0 · 1:25

**Trên slide**

| Tự động · 55% | Người dùng · 45% |
|---|---|
| Chất lượng · 30% | Độ mới · 10% |
| Lineage · 10% | Bảo mật · 10% |
| Nguồn gốc · 10% | Tuân thủ truy cập · 10% |
| Tài liệu · 5% | Chủ sở hữu · 5% |
| | Lịch sử sự cố · 10% |

*Trọng số trong bảng dùng bộ mặc định của lựa chọn Khác.*

**Lời dẫn**

Người dùng bắt buộc chọn lĩnh vực. Có sáu nhóm gồm Y tế, Tài chính/ngân hàng, Dữ liệu công, Nghiên cứu, Thương mại/bán lẻ và IoT/cảm biến. Lựa chọn Khác yêu cầu mô tả bối cảnh và dùng bộ trọng số chung. Chẳng hạn, IoT đặt độ mới ở 25%, còn Y tế dành 15% cho bảo mật và 15% cho tuân thủ truy cập. Những trọng số này là cấu hình quy tắc do nhóm đề xuất. Chúng cần được kiểm chứng bằng phân tích độ nhạy.

## 09 · Tính điểm và độ bao phủ · 1:40

**Trên slide**

- **Điểm của một phần** = Σ(trọng số phép đo × điểm đo) / Σ(trọng số đã đo)
- **Độ bao phủ của một phần** = Σ(trọng số đã đo) / Σ(trọng số áp dụng) × 100%
- **Điểm dataset** = tỷ trọng tự động × điểm tự động + tỷ trọng người dùng × điểm người dùng
- Ví dụ minh họa với **Khác** và đủ bằng chứng: 0,55 × 90 + 0,45 × 80 = **85,5/100**

**Lời dẫn**

Trọng số của tiêu chí được phân bổ đều giữa các nhãn phép kiểm tra áp dụng. Nếu cùng nhãn tự động được đo ở nhiều bảng, các bảng chia đều trọng số của nhãn đó. Chẳng hạn, nếu nhãn kiểm tra ô có giá trị áp dụng cho ba bảng, mỗi bảng đóng góp một phần ba trọng số nhãn. Việc này giúp phép kiểm tra áp dụng cho nhiều bảng giữ đúng tỷ trọng trong tiêu chí. Hệ thống tính điểm và độ bao phủ riêng cho phần tự động và phần người dùng, sau đó gộp theo tỷ trọng của lĩnh vực. Điểm tổng xuất hiện khi hai phần đủ các mục áp dụng. Điểm minh họa 85,5 dùng hai đầu vào giả định.

## 10 · Đọc kết quả và bằng chứng trên giao diện · 1:20

**Trên slide**

- Điểm bảng gồm các phép tự động áp dụng cho bảng đó.
- Điểm dataset kết hợp bằng chứng toàn bộ tập dữ liệu và kết quả theo bảng.
- **Trống** · chưa có đánh giá. **0 điểm** · đã đánh giá với kết quả bằng 0.
- Khóa chính đã xác nhận bị thiếu hoặc trùng → trạng thái **bị chặn**.

**Lời dẫn**

Độ bao phủ cho biết bao nhiêu phần trọng số áp dụng đã được đánh giá. Hai trường hợp điểm bằng 0 và chưa đánh giá cho ý nghĩa khác nhau trên dashboard. Ví dụ, tuân thủ truy cập có hai nhãn là quyền công khai và giấy phép. Trong bộ Khác, mỗi nhãn chiếm 5% điểm tổng. Khi một ô còn trống, phần đã đo vẫn hiện điểm thành phần và độ bao phủ, còn điểm tổng chưa hiện. Khóa chính đã xác nhận có lỗi sẽ đổi trạng thái sang bị chặn ngay cả khi các phép đo khác cho điểm cao.

## 11 · Lịch sử và cảnh báo suy giảm · 1:25

**Trên slide**

- Xem và tải lại báo cáo của các lần chấm.
- So sánh với lần trước khi mô hình, lĩnh vực, quy tắc và phạm vi áp dụng tương thích.
- Cảnh báo khi điểm giảm ≥5 điểm ở cùng mức bao phủ, hoặc độ bao phủ giảm ≥10 điểm phần trăm.
- Giữ lịch sử theo phiên bản. Có thao tác sửa đầu vào và xóa lịch sử.

**Lời dẫn**

Điểm giảm có thể do dữ liệu bị lỗi hoặc do cách đánh giá thay đổi. Vì vậy hệ thống kiểm tra sự tương thích trước khi báo chênh lệch điểm. Ví dụ, đổi từ cấu hình IoT sang Y tế sẽ đổi trọng số và bối cảnh đánh giá. Báo cáo cũ giữ mô hình tại thời điểm chấm. Hai mức 5 và 10 là ngưỡng cảnh báo thử nghiệm. Khi trình bày, phân biệt việc nhìn thấy điểm giảm với việc mức giảm vượt ngưỡng cảnh báo.

## 12 · Demo từ hai bảng đến báo cáo · 2:15

**Trên slide**

**Tải ZIP → Metadata → Đánh giá → Kết quả → Lịch sử**

- Bản gốc có hai bảng và một quan hệ hợp lệ.
- Bản lỗi thay một khóa tham chiếu bằng giá trị không tồn tại ở bảng cha.
- Đối chiếu tỷ lệ tham chiếu lỗi, điểm chất lượng, điểm tổng và độ bao phủ.

**Kịch bản thao tác**

| Thời gian | Trình chiếu | Lời dẫn |
|---|---|---|
| 0:00–0:30 | Tạo phiên bản và chọn ZIP nhỏ có bảng cha, bảng con, README.md. | Worker chờ đủ tệp theo manifest rồi mới profiling. |
| 0:30–1:00 | Mở Metadata của bản gốc đã xử lý và nhìn quan hệ theo person_id. | Giải thích vai trò bảng cha, bảng con và dòng có tham chiếu lỗi. |
| 1:00–1:35 | Mở Đánh giá, chọn Khác và nhập mô tả. Xem các mục tự động và điểm thủ công. | Nêu cách 55% và 45% được kết hợp khi có đủ dữ liệu. |
| 1:35–2:15 | Mở Kết quả và Lịch sử của bản lỗi đã chuẩn bị. | Chỉ ra điểm giảm trong khi độ bao phủ giữ nguyên. Có thể chuyển thẳng qua slide 13 nếu job đang chạy. |

Chuẩn bị hai phiên bản đã profiling và chấm với cùng tên dataset, cùng lựa chọn lĩnh vực và cùng biểu mẫu đánh giá. Chuẩn bị sẵn ảnh Metadata, Kết quả và Lịch sử của chính bản chạy trước buổi trình bày để dùng khi thời gian demo ngắn.

## 13 · Kiểm chứng bằng dữ liệu có đối chứng · 1:25

**Trên slide**

| Kịch bản | Chất lượng | Điểm dataset | Độ bao phủ |
|---|---:|---:|---:|
| Bản gốc | 100,00 | 83,50 | 100% |
| Một ô thiếu | 97,22 | 82,67 | 100% |
| Một dòng trùng | 94,44 | 81,83 | 100% |
| Một khóa ngoại lỗi | 88,89 | 80,17 | 100% |

*Số đo chạy local trên SQLite bằng mã hiện tại. Hai bảng tổng cộng 5 dòng. Giữ cấu hình Khác và mọi điểm thủ công ở 80 cho cả bốn ca.*

**Lời dẫn**

Mỗi ca chỉ thay một yếu tố. Thay 002 bằng 003 ở bảng con tạo một tham chiếu lỗi, kéo điểm chất lượng từ 100 xuống 88,89 và điểm tổng từ 83,50 xuống 80,17. Độ bao phủ vẫn 100% vì tập các phép đo áp dụng đã được đánh giá đầy đủ. Chênh lệch 3,33 điểm còn dưới ngưỡng cảnh báo 5 điểm. Không dùng mức giảm của bộ nhỏ để suy rộng sang dữ liệu khác. Bộ test worker và định dạng hiện có 12 ca đạt và hai ca được bỏ qua do thiếu thư viện Excel và Parquet trong phiên kiểm tra.

## 14 · Giới hạn và hướng phát triển · 1:25

**Trên slide**

| Giới hạn hiện tại | Hướng phát triển |
|---|---|
| JSONL MongoDB lồng nhau bị từ chối | Chuẩn hóa Extended JSON và đo lại luồng trên dữ liệu thật |
| Điểm thủ công phụ thuộc người đánh giá | Lưu lý do, nguồn bằng chứng và đối chiếu giữa người chấm |
| Ngưỡng tải lớn cao hơn quy mô đã đo | Đo thời gian, RAM và dung lượng tạm trên Docker và Cloud Run |
| Thiếu nhãn sự cố độc lập | Đánh giá điểm theo thời gian và so sánh với mô hình học máy |

**Lời dẫn**

Ý tưởng nghiên cứu tiếp theo là quan sát điểm tại một thời điểm rồi kiểm tra sự cố xảy ra sau đó. Nhãn sự cố phải đến từ nguồn độc lập. Khi thử mô hình học máy, chia dữ liệu theo thời gian và tránh đưa thông tin xảy ra sau thời điểm dự đoán vào đầu vào. Các ca tạo lỗi ở slide trước đánh giá độ nhạy của quy tắc. Phần tương quan với sự cố và so sánh với học máy vẫn là việc cần thực nghiệm.

## 15 · Kết luận và hỏi đáp · 0:40

**Trên slide**

- Từ tệp dữ liệu đến báo cáo độ tin cậy theo phiên bản
- Chấm theo 9 tiêu chí, hiển thị điểm, độ bao phủ và căn cứ
- Đã kiểm chứng phản ứng của điểm với lỗi thiếu, trùng và sai tham chiếu

**Lời dẫn**

Kết quả chính của nhóm là nguyên mẫu theo dõi được từ tệp đầu vào đến báo cáo, giúp người xem biết dữ liệu được chấm theo quy tắc nào và còn thiếu bằng chứng gì. Thí nghiệm nhỏ cho thấy điểm giảm theo hướng dự kiến khi dữ liệu phát sinh lỗi. Nhóm xin ý kiến về cách hiệu chỉnh trọng số và thiết kế thực nghiệm với nhật ký sự cố thực tế.

---

## Phụ lục dùng khi chuẩn bị và hỏi đáp

### Tái lập bảng đối chứng

Tạo hai tệp CSV từ nội dung dưới đây. Thử từng biến thể trên một bản sao, giữ cùng cách chấm và không nhập URL nguồn. Để tái lập số trên slide 13, sử dụng hai CSV trực tiếp, không kèm README.md và đặt mọi điểm thủ công bằng 80. Trong lần kiểm chứng này, manifest có SHA-256 và gắn với phiên bản cùng lần profiling.

~~~csv
person_id
001
002
~~~

~~~csv
person_id,event
001,x
002,y
001,z
~~~

- **Thiếu** · thay dòng 002,y bằng 002,
- **Trùng** · thay dòng 001,z bằng 001,x
- **Sai tham chiếu** · thay dòng 002,y bằng 003,y

### Câu hỏi có thể gặp

| Câu hỏi | Trả lời ngắn |
|---|---|
| Điểm 85 có nghĩa 85% xác suất dữ liệu đúng không? | 85 là chỉ số trên thang 100 theo quy tắc, trọng số và bằng chứng hiện có. Muốn diễn giải theo xác suất cần hiệu chỉnh trên dữ liệu độc lập. |
| Vì sao một bảng có điểm cao nhưng dataset thấp hơn? | Dataset còn dùng các tiêu chí và bằng chứng chung, gồm phần người dùng đánh giá. Sai liên kết cũng có thể ảnh hưởng đến chất lượng chung. |
| SHA-256 khớp nói được gì? | Nó xác nhận tệp khớp với bản tham chiếu về nội dung theo byte. Muốn biết nguồn tham chiếu có đáng tin phải xem bên cung cấp và cách thu thập. |
| Có thể tuyên bố hệ thống xử lý được 10 GiB chưa? | 10 GiB là giới hạn mặc định trong code. Cần đo riêng toàn bộ luồng với tệp lớn đại diện trên môi trường triển khai. |
| Lỗi dữ liệu xuất hiện nhưng hệ thống chưa cảnh báo thì sao? | Mở báo cáo để xem chênh lệch và các phép đo. Cảnh báo phụ thuộc mức giảm, độ bao phủ và sự tương thích của cấu hình. |
| Vì sao chưa chứng minh điểm dự báo sự cố? | Cần lịch sử sự cố độc lập theo thời gian. Dữ liệu gieo lỗi hiện kiểm tra phản ứng của điểm trước những thay đổi đã biết. |

### Mã nguồn để đối chiếu

- **Tiếp nhận và giao diện** · trust_workspace/server.py, trust_workspace/static/app.js
- **Định dạng, profiling và đối chiếu nguồn** · trust_workspace/formats.py, trust_workspace/profiling.py, trust_workspace/sources.py
- **Chấm, lịch sử và lưu trữ** · trust_workspace/model.py, trust_workspace/workflow.py, trust_workspace/storage.py
- **Triển khai và kiểm thử** · trust_workspace/compose.yaml, trust_workspace/deploy.sh, trust_workspace/test_formats.py, trust_workspace/test_workspace.py, trust_workspace/verify_olist.py
- **Lưu ý khi trình bày** · Một số ngưỡng dung lượng trong README còn theo bản cũ. Các ngưỡng slide 5 lấy từ formats.py. Bộ MongoDB–MySQL thật và quy mô tải tối đa chưa được đo trong lần rà soát này.

