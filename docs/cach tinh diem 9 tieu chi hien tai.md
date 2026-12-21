# Cách Workspace hiện đang tính 9 tiêu chí

## 1. Phạm vi

Tài liệu mô tả hành vi trong mã hiện tại của Workspace, model 8.7 trên branch phát triển. Các phần Quality, Lineage, Provenance, Freshness, Access compliance, Ownership, Documentation và Incident history giữ mô tả cách tính trước thay đổi tương ứng rồi trình bày phần đã thêm ở dưới. Đây là tài liệu hiện trạng, khác với [thiết kế cải tiến](huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md).

Nguồn đối chiếu là [model.py](../trust_workspace/model.py), [profiling.py](../trust_workspace/profiling.py), [workflow.py](../trust_workspace/workflow.py), [sources.py](../trust_workspace/sources.py) và [app.js](../trust_workspace/static/app.js). Các ví dụ số là dữ liệu giả định để giải thích công thức. Chưa chạy một phiên đánh giá thực tế để xác nhận các số ví dụ.

### Cách đọc đánh giá từng tiêu chí con

Mỗi mục gồm đầu vào, pipeline, công thức và đầu ra hiện tại, tiếp theo là liên kết dòng mã, mức hoàn thiện, hướng cải thiện và ví dụ kiểm chứng.

- **Một phần** nghĩa là phép đo có logic cụ thể, còn thiếu phạm vi hoặc quy tắc nghiệp vụ.
- **Hạn chế** nghĩa là chỉ báo hiện tại phản ánh một khía cạnh hẹp của tiêu chí.
- **Chưa tự động** nghĩa là hệ thống dùng rating nhập tay. Cần kiểm chứng cách người dùng quy đổi thành điểm.
- Nhận xét về độ chính xác dựa trên việc đọc mã và đối chiếu ý nghĩa phép đo. Chưa có kết quả chạy thực nghiệm để khẳng định độ chính xác trên dữ liệu thực.
- Các cải tiến và ví dụ kiểm chứng là đề xuất cho dự án. Nguồn nghiên cứu hỗ trợ phương pháp, chưa xác nhận các ngưỡng hoặc trọng số cụ thể của dự án. Xem [hướng phát triển](huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md) và [danh mục nguồn](../References/references.md).

## 2. Luồng tổng thể

~~~mermaid
flowchart TD
    A[Tệp dữ liệu và URL nguồn tùy chọn] --> B[Worker đọc và profiling]
    B --> C[Profile và kết quả đối chiếu nguồn]
    C --> D[4 tiêu chí tự động]
    C --> E[Thông tin gợi ý trên giao diện]
    E --> F[Người dùng nhập điểm 0 đến 100 theo nhãn]
    F --> G[5 tiêu chí thủ công]
    D --> H[Tổng hợp theo vector domain]
    G --> H
    H --> I[Điểm dataset hoặc null, coverage và trạng thái]
    I --> J[Lưu report và so sánh lịch sử]
~~~

1. Worker trong `workflow.execute` đọc tệp gốc, tạo manifest có SHA-256 và chạy profiling. Nếu có URL nguồn, bước `sources.verify` cố gắng lấy thông tin hoặc đối chiếu.
2. `profiling.py` tạo thống kê bảng, cột, khóa, kiểm tra miền và quan hệ. Kết quả lưu trong profile cùng phiên bản và lần chạy.
3. Giao diện hiển thị kết quả tự động và ngữ cảnh metadata cho các nhãn cần người dùng chấm. Người dùng chọn domain và nhập điểm từng nhãn.
4. `model.evaluate` xác thực form, tính phần tự động qua `automatic_evaluation` và phần thủ công qua `manual_evaluation`.
5. `summarize` tổng hợp các check. Dataset chỉ có điểm tổng khi cả hai nhóm được xem là hoàn tất. Khóa đã xác nhận có thể tạo blocker.
6. Worker lưu kết quả, bằng chứng đầu vào và so sánh với lần chấm trước nếu có.

Có 4 chiều tự động là Quality, Lineage, Provenance, Documentation. Có 5 chiều thuộc nhóm người dùng cung cấp policy/bằng chứng là Freshness, Security, Access compliance, Ownership, Incident history. Một số check Freshness, Access và Ownership đã được tính từ policy/kết luận do người dùng khai báo; các rating publisher, owner/contact, security và incident vẫn cần người dùng nhập.

## 3. Quy tắc tổng hợp đang dùng

### 3.1. Điểm check

`ratio(n, d)` trả `100 × n / d` khi d khác 0, ngược lại trả null. Mỗi check có `label`, `score`, `weight`, `detail`, `na`, `scope`.

- `score = null` và `na = false` nghĩa là chưa có điểm cho check áp dụng.
- `na = true` loại check khỏi phép tổng hợp.
- Điểm 0 là một kết quả có điểm, vẫn được tính là đã đánh giá.
- Hệ thống hiện không có enum PASS/FAIL/UNKNOWN thống nhất trên mọi check. Một số check thể hiện bằng điểm và cờ `na`.

### 3.2. Điểm chiều và coverage

Trong `summarize`, với một chiều có các check không bị loại:

~~~text
active = tổng weight của check áp dụng
have = tổng weight của check có score
points = tổng (weight × score) của check có score
dimension_score = points / have, nếu have > 0
dimension_coverage = 100 × have / active, nếu active > 0
~~~

Nếu không có điểm thì điểm chiều là null. Nếu không có check áp dụng thì coverage chiều là null. Các check thủ công trong cùng chiều có trọng số bằng nhau.

Trước branch 8.1, nhóm tự động dùng trọng số nhãn bằng nhau rồi chia trọng số nhãn qua các bảng. Trên branch này, Quality dùng trọng số nhóm 30/25/20/15/10, Lineage dùng 25/50/25 và Provenance dùng 30/30/40. Mỗi trọng số nhóm được chia đều giữa các check cùng nhãn không N/A ở các bảng. Check chưa có điểm vẫn giữ trọng số nếu không bị gắn N/A.

Trong mỗi nhóm tự động hoặc thủ công, `summarize` cân theo trọng số chiều của domain. Phần đã đo của chiều có trọng số hiệu dụng bằng trọng số chiều nhân tỷ lệ trọng số check đã đo. Điểm nhóm là tổng đóng góp đã đo chia tổng trọng số hiệu dụng đã đo. Coverage nhóm dùng tổng trọng số chiều áp dụng làm mẫu số.

### 3.3. Điểm dataset và trạng thái

Với domain `other`, vector chung theo thứ tự Quality, Lineage, Provenance, Freshness, Security, Access, Ownership, Documentation, Incidents là 30, 10, 10, 10, 10, 10, 5, 5, 10 phần trăm.

Khi các check áp dụng đã có điểm, cách tính tổng hiện tại là:

~~~text
T = (automatic_score × automatic_share + manual_score × manual_share) / 100
coverage = (automatic_coverage × automatic_share
          + manual_coverage × manual_share) / 100
~~~

`automatic_share` và `manual_share` là tổng trọng số của 4 và 5 chiều tương ứng. Với `other` là 55% và 45%. Điểm nhóm được làm tròn đến 2 chữ số trước khi tính điểm dataset.

`evaluate` chỉ gán điểm dataset nếu cả hai nhóm có `complete = true`. Nếu còn check áp dụng chưa có điểm, `dataset.score` là null, dù điểm nhóm hoặc chiều vẫn có thể có giá trị. `status` là `blocked` khi có blocker, còn lại là `assessed` nếu hoàn tất hoặc `provisional` nếu chưa hoàn tất. Blocker hiện được tạo từ khóa bảng đã chọn có dòng thiếu hoặc trùng. Một lần chấm bị chặn vẫn có thể có điểm nếu các nhóm hoàn tất.

Lưu ý cách ghép hai nhóm dùng tỷ trọng 55/45 hoặc tỷ trọng domain tương ứng, kể cả khi có chiều không áp dụng trong nhóm. Đây là hành vi hiện tại. Khi có N/A, không nên mặc định công thức này bằng một phép chuẩn hóa duy nhất trên tất cả check.

### 3.4. Trọng số theo domain

| Domain | Quality | Lineage | Provenance | Freshness | Security | Access | Ownership | Documentation | Incidents |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| healthcare | 25 | 10 | 10 | 10 | 15 | 15 | 5 | 5 | 5 |
| finance | 25 | 15 | 10 | 15 | 10 | 10 | 5 | 5 | 5 |
| public_data | 25 | 10 | 20 | 15 | 5 | 5 | 10 | 5 | 5 |
| research | 30 | 15 | 20 | 5 | 5 | 5 | 5 | 10 | 5 |
| commerce | 25 | 10 | 10 | 15 | 10 | 10 | 5 | 5 | 10 |
| iot | 30 | 10 | 5 | 25 | 5 | 5 | 5 | 5 | 10 |
| other | 30 | 10 | 10 | 10 | 10 | 10 | 5 | 5 | 10 |

Các giá trị là phần trăm trong mã. Domain được chọn khi chấm. Mô tả là bắt buộc với `other`. Mục đích sử dụng được lưu trong form, chưa tự sinh vector riêng cho từng mục đích.

## 4. Quality

**Trọng số chiều** 30% trong domain `other`, có thể thay đổi theo domain. Quality hiện được tính từ contract theo bảng, không còn dùng duplicate toàn dòng làm thành phần điểm. Năm nhóm theo thiết kế được gán trọng số 30/25/20/15/10. Nhóm không áp dụng có căn cứ được loại và các nhóm còn áp dụng được chuẩn hóa trong phép tổng hợp. Bằng chứng còn thiếu ở nhóm đã bật vẫn là chưa có điểm và làm giảm coverage.

**Ranh giới giữa hệ thống ban đầu và thay đổi trên branch này**

| Phần | Hệ thống ban đầu (model 8.0, trước commit phát triển) | Cải tiến được mang vào branch này (Quality hiện ở model 8.7) |
|---|---|---|
| Completeness | Tính trên mọi ô của mọi cột; cột tùy chọn cũng nằm trong mẫu số. | Dùng danh sách cột `required`; chưa khai báo cột bắt buộc thì UNKNOWN. |
| Validity | Gộp các lượt rule có sẵn; không có lượt thì N/A. | Người dùng bật/tắt `check_validity`; bật mà thiếu rule thì UNKNOWN, tắt thì N/A. |
| Uniqueness | Chủ yếu dùng `key_passed` theo khóa Olist; khóa tùy chọn chưa là phép đo Quality tổng quát. | Dùng khóa Olist hoặc một cột người dùng xác nhận; dòng thiếu/trùng khóa không đạt. |
| Referential integrity | Dùng quan hệ đã phát hiện; không có quan hệ thì N/A. | `check_refs` điều khiển áp dụng; bật mà không có quan hệ thì UNKNOWN. |
| Business consistency | Không có check. | Đã có slot trọng số 10%, nhưng hiện luôn N/A vì chưa có rule engine. |
| Duplicate rows và tổng hợp | Có check “Dòng phân biệt”; các nhãn áp dụng chia đều trọng số. | Duplicate toàn dòng chỉ là chẩn đoán; năm nhóm có trọng số 30/25/20/15/10, chuẩn hóa trên nhóm áp dụng; nhiều bảng chia đều trọng số trong cùng nhóm. |

Các phần dưới đây mô tả riêng input, pipeline, công thức, output và giới hạn của từng thay đổi. “Cải tiến trên branch” không có nghĩa là mọi chiều Quality đã tự động được kiểm chứng: lựa chọn contract và khóa vẫn do người dùng xác nhận, còn Business consistency chưa được triển khai.

### 4.1. Completeness

**Cách tính trước branch 8.1** Input là `rows`, số cột và `columns[].missing`. Scorer cộng thiếu của mọi cột rồi tính `100 × (rows × số_cột − tổng_ô_thiếu) / (rows × số_cột)`. Output là check “Ô có giá trị”. Cột tùy chọn vẫn nằm trong mẫu số, còn cấu hình `required` chưa được dùng.

**Cách tính trên branch 8.1** Dùng `required` làm contract và chỉ tính ô trong các cột được chọn.

- **Input** `tables[table].required`, `rows` và `columns[].missing`.
- **Pipeline** Scorer chỉ cộng số ô thiếu của các cột người dùng khai báo bắt buộc. Danh sách rỗng chưa xác định contract nên check là UNKNOWN, không cho điểm 0 hay tự coi tất cả cột là bắt buộc.
- **Công thức** `100 × (rows × số_cột_bắt_buộc − tổng_ô_thiếu_bắt_buộc) / (rows × số_cột_bắt_buộc)`.
- **Output** Tử số, mẫu số và danh sách cột bắt buộc được ghi trong chi tiết check.
- **Mức hoàn thiện** Đã nối cấu hình `required` vào điểm. Độ chính xác phụ thuộc người thiết kế contract. Chưa hỗ trợ điều kiện bắt buộc theo trạng thái bản ghi hay theo từng giai đoạn.
- **Kiểm thử đề xuất** Hai cột bắt buộc, 100 dòng, tổng 200 ô, 10 ô thiếu phải ra 95. Ô thiếu ở cột tùy chọn không đổi điểm. Danh sách required rỗng phải có score null và coverage thấp hơn.

**Mã** [model.py](../trust_workspace/model.py) · [profiling.py](../trust_workspace/profiling.py)

### 4.2. Validity

**Cách tính trước branch 8.1** Input là `validity[]` với `passed` và `total`. Scorer gộp theo `100 × tổng passed / tổng total`. Rule chủ yếu được tạo cho một số bảng Olist; cờ `check_validity` chưa điều khiển phép đo. Tổng lượt bằng 0 thì N/A. Output là check “Miền giá trị hợp lệ”.

**Cách tính trên branch 8.1** Cờ `check_validity` quyết định áp dụng phép đo. Bật mà không có lượt kiểm tra trở thành UNKNOWN.

- **Input** `check_validity` trong cấu hình bảng và `validity[]` từ profiler với số `passed` và `total`.
- **Pipeline** Khi bật, gộp các lượt kiểm tra rule hiện có. Khi tắt, check là N/A. Bật nhưng profiler không có rule tương ứng sẽ là UNKNOWN để việc thiếu rule không tạo điểm giả.
- **Công thức** `100 × tổng lượt đạt / tổng lượt kiểm tra`.
- **Output** Tỷ lệ và chi tiết lượt kiểm tra; điểm validity hiện chưa chứng minh tính đúng ngữ nghĩa hoặc đối chiếu với nguồn sự thật.
- **Mức hoàn thiện** Cấu hình nay điều khiển điểm và thiếu rule được phản ánh. Thư viện rule vẫn hẹp, chủ yếu là nhận diện một số bảng Olist. Chưa có contract rule do người dùng khai báo.
- **Kiểm thử đề xuất** Rule 99/100 và 450/500 cho 549/600 = 91,5. Bật mà không có rule phải UNKNOWN. Tắt rule phải N/A. Thêm kiểm thử số âm, chuỗi sai kiểu, null và giá trị biên cho từng rule.

**Mã** [model.py](../trust_workspace/model.py) · [profiling.py](../trust_workspace/profiling.py)

### 4.3. Uniqueness

**Cách tính trước branch 8.1** Input là tên bảng Olist, cấu hình khóa Olist, `key_passed` và tổng dòng. Công thức `100 × key_passed / rows`, output là check “Dòng có khóa Olist đầy đủ và duy nhất”. Khóa người dùng chọn cho bảng bất kỳ chỉ tạo blocker, chưa được tính thành uniqueness trong Quality.

**Cách tính trên branch 8.1** Khóa Olist tiếp tục dùng phép composite key hiện có. Khóa một cột đã xác nhận dùng số dòng singleton của cột đó.

- **Input** Khóa đã chọn trong form. Hỗ trợ `@olist` hoặc một cột khóa hiện có. Profiler cung cấp số dòng singleton.
- **Pipeline** Khóa Olist dùng phép đo composite key đã có. Khóa một cột dùng `columns[].singleton`. Khóa chưa khai báo được đánh dấu N/A. Blocker khóa và điểm uniqueness cùng dựa trên khóa được chọn.
- **Công thức** `100 × số dòng có khóa đầy đủ và xuất hiện đúng một lần / tổng dòng`.
- **Output** Số dòng đạt, tổng dòng và cột khóa trong chi tiết check.
- **Mức hoàn thiện** Khóa được chọn đã đi vào điểm trên mọi bảng. Khóa ghép tùy biến chưa hỗ trợ. Các dòng trong cụm khóa trùng đều tính không đạt, đây là định nghĩa uniqueness theo dòng.
- **Kiểm thử đề xuất** Với khóa A,A,B,null, điểm phải 25/100. Khóa ghép Olist cần kiểm thử trường hợp thiếu một thành phần, cặp duy nhất và cặp trùng. Khóa không tồn tại phải bị từ chối ở validate.

**Mã** [model.py](../trust_workspace/model.py) · [profiling.py](../trust_workspace/profiling.py)

### 4.4. Referential integrity

**Cách tính trước branch 8.1** Input là `refs[]` với số tham chiếu khớp và tổng số tham chiếu không rỗng. Công thức `100 × tổng passed / tổng total`. Quan hệ được lấy từ quy tắc Olist hoặc suy đoán; cờ `check_refs` chưa điều khiển phép đo. Tổng bằng 0 thì N/A. Output là check “Toàn vẹn tham chiếu”.

**Cách tính trên branch 8.1** Cờ `check_refs` điều khiển check. Nếu bật mà không có quan hệ khả dụng thì UNKNOWN để tránh cho điểm như thể đã kiểm tra đạt.

- **Input** `check_refs` và danh sách `refs` profiler phát hiện, gồm bảng con, bảng cha, `passed`, `total`.
- **Pipeline** Khi bật, scorer gộp các quan hệ có sẵn. Khi không bật là N/A. Khi bật mà không tìm thấy quan hệ là UNKNOWN. Quan hệ phát hiện từ quy tắc Olist hoặc suy đoán tên cột hiện có.
- **Công thức** `100 × tổng tham chiếu khớp / tổng tham chiếu không rỗng đã kiểm tra`.
- **Output** Tổng số khớp trên tổng số tham chiếu đã kiểm tra.
- **Mức hoàn thiện** Cờ `check_refs` đã điều khiển điểm và tránh coi không tìm thấy quan hệ là điểm hoàn hảo. Quan hệ suy đoán chưa yêu cầu xác nhận và khóa con rỗng vẫn ngoài mẫu số. Chưa có ID policy ổn định để phân biệt quan hệ kỳ vọng với quan hệ khám phá.
- **Kiểm thử đề xuất** 97/100 quan hệ khớp ra 97. Bật kiểm tra nhưng không có quan hệ phải UNKNOWN. Tắt kiểm tra phải N/A. Kiểm tra giá trị null riêng để xác nhận không bị tính nhầm vào integrity.

**Mã** [model.py](../trust_workspace/model.py) · [profiling.py](../trust_workspace/profiling.py)

### 4.5. Business consistency

**Cách tính trước branch 8.1** Không có check business consistency trong scorer cũ.

**Cách tính trên branch 8.1** Nhóm được khai báo với trọng số 10% theo thiết kế nhưng luôn N/A vì Workspace chưa có schema để khai báo rule nghiệp vụ và chưa có evaluator.

- **Input** Cần rule nghiệp vụ được khai báo và xác nhận theo mục đích sử dụng.
- **Pipeline hiện tại** Chưa có định dạng rule hay evaluator. Check được đánh dấu N/A với giải thích, vì thế không cộng điểm và không làm giảm coverage cho mục chưa được đưa vào policy.
- **Công thức dự kiến** `100 × số lượt kiểm tra nghiệp vụ đạt / số lượt kiểm tra áp dụng`.
- **Mức hoàn thiện** Chưa triển khai. Không được xem Quality là đã bao quát business consistency. Đây là thiếu sót quan trọng so với mô hình 5 nhóm trong tài liệu hướng phát triển.
- **Kiểm thử đề xuất** Khi triển khai rule, dùng 900/1.000 = 90. Kiểm tra rule theo đơn vị, thời điểm và trạng thái nghiệp vụ. Thiếu rule kỳ vọng phải UNKNOWN. Mỗi rule cần ID, phiên bản, scope, tử số, mẫu số và ngưỡng riêng.

**Mã hiện tại** [model.py](../trust_workspace/model.py)

### 4.6. Duplicate rows và tổng hợp Quality

**Cách tính trước branch 8.1** Input Quality gồm số dòng trùng toàn bộ, số ô thiếu, validity, khóa Olist và FK. Check “Dòng phân biệt” dùng `100 × (rows − duplicate_rows) / rows`. Check “Ô có giá trị” tính trên toàn bộ ô. Các nhãn check không N/A được cân tổng trọng số bằng nhau trong Quality, chia đều trọng số nhãn qua các bảng. Hệ thống chưa dùng bộ 30/25/20/15/10; trùng toàn dòng và uniqueness có thể cùng góp điểm. Output là điểm Quality tổng hợp theo các check có điểm và coverage hiện tại.

**Cách tính trên branch 8.1** Duplicate toàn dòng chỉ còn là thống kê chẩn đoán. Bốn nhóm có phép đo áp dụng nhận trọng số 30/25/20/15; Business consistency hiện N/A. Check cùng nhóm qua nhiều bảng chia đều trọng số nhóm.

Số dòng trùng toàn bộ vẫn do profiler tính và hiển thị như thống kê chẩn đoán. Nó không còn là điểm Quality riêng, để tránh cộng phạt trùng với uniqueness khi cùng nguyên nhân. Muốn dùng duplicate rows làm quy tắc chất lượng cần policy riêng xác định bảng nào cấm bản sao toàn dòng.

Năm nhóm Quality có trọng số đề xuất lần lượt là Completeness 30%, Validity 25%, Uniqueness 20%, Referential integrity 15% và Business consistency 10%. Check cùng nhóm ở nhiều bảng chia đều trọng số của nhóm. Check N/A bị loại, các nhóm áp dụng được chuẩn hóa. Check bật nhưng thiếu kết quả giữ UNKNOWN và làm giảm coverage. Vì vậy Quality có thể có điểm tạm nếu một nhóm UNKNOWN, nhưng dataset chỉ nhận điểm tổng khi cả phần tự động và phần người dùng hoàn tất theo quy tắc scorer.

Trọng số nội bộ này là baseline thử nghiệm trong thiết kế, chưa hiệu chỉnh thực nghiệm. Cần kiểm tra độ nhạy trên dữ liệu sạch và các biến thể gieo lỗi trước khi xem là chuẩn dự án.

**Kiểm thử tổng hợp đề xuất** C=96, V=98, U=99, R=97, B=90 phải ra 96,65. Trong mã hiện tại B luôn là N/A vì chưa có cấu hình để bật nhóm này. Sau khi thêm policy rule, nếu B được yêu cầu mà chưa có kết quả thì coverage Quality phải giảm 10 điểm phần trăm và điểm chỉ là tạm tính. Kiểm tra nhiều bảng để xác nhận tổng trọng số của mỗi nhóm không tăng chỉ vì nhóm xuất hiện ở nhiều bảng.

**Nguồn thiết kế** [Deequ](https://doi.org/10.14778/3229863.3229867) · [Pipino](https://doi.org/10.1145/505248.506010) · [Aljumaili](https://doi.org/10.1108/VJIKMS-11-2015-0059) · [Hướng phát triển](huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md)

## 5. Lineage

### 5.1. Manifest gắn với phiên bản và lần profiling

- **Input** `profile.version`, `profile.run`, `profile.manifest` và SHA-256 của từng mục manifest.
- **Pipeline** Worker tạo manifest khi đọc tệp. Scorer kiểm tra version và run có giá trị, manifest không rỗng và mọi mục có SHA-256.
- **Công thức** Đủ các điều kiện → 100, thiếu điều kiện → null.
- **Output** Một check ở cấp dataset với số tệp trong detail. Lineage chỉ có một check tự động.
- **Giới hạn** Điểm phản ánh liên kết manifest với lần chạy trong Workspace. Mã chưa tính độ bao phủ các bước biến đổi upstream hoặc truy vết từng bản ghi.

**Cách tính trước branch 8.1** Một check duy nhất: đủ `version`, `run`, manifest không rỗng và SHA-256 ở mọi mục thì 100, thiếu điều kiện thì null.

**Đối chiếu mã hiện tại** [workflow.py](../trust_workspace/workflow.py) · [model.py](../trust_workspace/model.py)

**Mức hoàn thiện trước branch 8.1** Hạn chế. Check chỉ xác nhận manifest, version và run, chưa tính liên kết bảng hay các bước xử lý.

**Mức hoàn thiện trên branch 8.1** Đã thêm liên kết input-to-table và activity cho ba bước. Độ chính xác giới hạn ở pipeline nhận dữ liệu và profiling trong Workspace, chưa xác nhận upstream hoặc lịch sử tạo dữ liệu trước khi nạp.

**Hướng phát triển tiếp theo** Bổ sung ID và phiên bản logic cho từng bước, lưu cấu hình biến đổi, kết nối lineage downstream và nguồn upstream có bằng chứng. Ghi UNKNOWN cho upstream chưa biết. Dùng mô hình thực thể và hoạt động của W3C PROV, OpenLineage.

**Kiểm chứng đề xuất** Một bước bắt buộc không có liên kết thì coverage hoặc điểm lineage phải phản ánh phần thiếu theo rubric đã chốt.

**Nguồn tham khảo** [W3C PROV](https://www.w3.org/TR/prov-overview/) · [OpenLineage](https://openlineage.io/docs/spec/object-model/) · [Buneman](https://doi.org/10.1007/3-540-44503-X_20)

### 5.2. Lineage sau thay đổi trên branch 8.1

**Mục tiêu trong phạm vi hiện tại** Ghi được đường đi nội bộ từ tệp đã nhận tới bảng đã profile. Đây chưa phải lineage đầy đủ của upstream trước khi tệp được tải lên hoặc của từng bản ghi.

- **Input** Manifest đầu vào gồm tên và SHA-256; các bảng đầu ra của profiling; các bộ ba đầu vào/đầu ra từ bước expand, prepare và profile.
- **Pipeline** Worker ánh xạ mỗi tệp trực tiếp hoặc thành viên ZIP tới tệp đầu vào trong manifest. Với mỗi bảng đã profile, lưu tên nguồn, tên input cha, checksum input, checksum bảng và sheet nếu có. Worker ghi ba activity expand, prepare, profile, mỗi activity có ID theo run, version, trạng thái hoàn tất, input refs và output refs.
- **Công thức** Lineage gộp ba check. Manifest/version/run/checksum chiếm 25%. Liên kết bảng đầu ra tới input có checksum khớp manifest chiếm 50%. Ba activity bắt buộc có run/version và refs đầu vào/đầu ra chiếm 25%. Điểm check tỷ lệ dùng 100 × số đạt / số áp dụng. Check thiếu ở profile mới là UNKNOWN. Profile tạo trước 8.1 loại hai check mới khỏi mẫu số để giữ khả năng đọc điểm theo cách cũ.
- **Output** Ba check ở dimension Lineage, gồm tỷ lệ, chi tiết liên kết bảng và số activity có bằng chứng. Profile lưu object lineage với scope workspace_ingest_to_profile.
- **Mức hoàn thiện** Đã thêm liên kết có checksum và dấu vết ba bước trong pipeline nhận dữ liệu. Độ chính xác ở phạm vi Workspace từ input tới profiling. Activity hiện ghi nhận việc bước hoàn tất và refs, chưa lưu phiên bản mã/thiết lập biến đổi, lineage downstream hoặc nguồn upstream.
- **Kiểm thử đề xuất** Một tệp CSV hợp lệ phải nối đúng input tới bảng và đạt các activity. ZIP có hai CSV phải nối cả hai bảng về archive cha và cùng checksum archive. Excel hai sheet phải tạo hai output links về cùng input. Thiếu manifest digest, sai digest input/output, thiếu một link, sai run/version hoặc thiếu activity phải làm check tương ứng giảm điểm/coverage. Profile cũ không có object lineage phải giữ hành vi điểm cũ. Kiểm tra thêm manifest rỗng và nhiều tệp.

**Mã** [workflow.py](../trust_workspace/workflow.py) · [model.py](../trust_workspace/model.py) · [profiling.py](../trust_workspace/profiling.py) · [formats.py](../trust_workspace/formats.py)

**Nguồn thiết kế** [W3C PROV](https://www.w3.org/TR/prov-overview/) · [OpenLineage](https://openlineage.io/docs/spec/object-model/) · [Hướng phát triển](huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md)

## 6. Provenance

**Trọng số chung 10%.** Scorer dùng thông tin đối chiếu trong profile. Có ba loại check.

### 6.1. Có URL nguồn

**Cách tính trước branch 8.2** Có URL nhận 100, không có URL nhận 0. Check chỉ xem URL có tồn tại.

- **Input** `profile.source_verification.url`.
- **Pipeline** Worker gọi bước đối chiếu nguồn khi profiling. Scorer kiểm tra URL có giá trị hay không.
- **Công thức** Có URL → 100, không có → 0.
- **Output** Check cấp dataset, kèm URL hoặc thông báo chưa cung cấp.
- **Giới hạn** Điểm này phản ánh sự hiện diện của URL. Ngay cả khi đối chiếu nguồn không thành công, URL được ghi nhận vẫn có thể nhận 100 ở check này.

**Đối chiếu mã** [sources.py:72](../trust_workspace/sources.py#L72) · [model.py:215](../trust_workspace/model.py#L215)

**Mức hoàn thiện và độ chính xác** Hạn chế. URL có giá trị là đủ nhận 100 ở check này, kể cả khi chưa đối chiếu được nội dung.

**Hướng cải thiện** Lưu URL là thông tin khai báo. Tách trạng thái nguồn đã xác minh khỏi sự hiện diện của URL. Dùng định danh nguồn và phiên bản có bằng chứng theo cách tiếp cận provenance của DataQ.

**Kiểm chứng đề xuất** URL có nhưng nguồn chưa xác minh phải được phân biệt với nguồn đã xác minh.

**Nguồn tham khảo** [DataQ](https://arxiv.org/abs/2307.15464) · [W3C PROV](https://www.w3.org/TR/prov-overview/)

### 6.2. Có SHA-256 tệp gốc

**Cách tính trước branch 8.2** Check riêng mỗi bảng. Có checksum tự tính nhận 100, thiếu checksum nhận 0. Checksum này nhận diện byte của tệp, không xác minh nhà phát hành hoặc nội dung đúng nghiệp vụ.

- **Input** `table.sha256` của từng bảng.
- **Pipeline** Profiler tính checksum từ tệp gốc tương ứng. Scorer kiểm tra giá trị có tồn tại.
- **Công thức** Có checksum → 100, thiếu → 0.
- **Output** Một check cho mỗi bảng.
- **Giới hạn** Checksum giúp định danh tệp. Việc có checksum chưa chứng minh nội dung đúng thực tế hoặc đúng nguồn công bố.

**Đối chiếu mã** [profiling.py:22](../trust_workspace/profiling.py#L22) · [profiling.py:272](../trust_workspace/profiling.py#L272) · [model.py:237](../trust_workspace/model.py#L237)

**Mức hoàn thiện và độ chính xác** Đúng cho phép định danh tệp khi checksum được tính, giới hạn ở nhận diện byte. Điểm 100 không chứng minh nguồn phát hành hay tính đúng của dữ liệu.

**Hướng cải thiện** Giữ checksum làm định danh và bằng chứng đối chiếu. Cân nhắc bỏ điểm riêng cho việc tự tạo checksum để tránh cộng điểm mặc định. Dùng nguồn tham chiếu độc lập cho kết luận provenance.

**Kiểm chứng đề xuất** Hai tệp khác byte phải có kết quả đối chiếu riêng dù đều có checksum.

**Nguồn tham khảo** [DataQ](https://arxiv.org/abs/2307.15464) · [W3C PROV](https://www.w3.org/TR/prov-overview/)

### 6.3. Khớp SHA-256 tham chiếu

**Cách tính trước branch 8.2** Mỗi bảng nhận 100 nếu SHA-256 bằng tham chiếu, 0 nếu khác. Có URL nhưng chưa có checksum tham chiếu là UNKNOWN; cả URL lẫn tham chiếu đều vắng thì N/A. `expected_sha` nhập trong form chưa tham gia check này.

- **Input** `table.sha256` và `table.source_evidence.expected_sha`.
- **Pipeline** `sources.verify` tìm tệp tham chiếu tương ứng và ghi checksum tham chiếu nếu tìm được một kết quả. Scorer so hai chuỗi checksum.
- **Công thức** Hai checksum bằng nhau → 100, khác nhau → 0. Có URL nhưng chưa có checksum tham chiếu → null, chưa đánh giá. Không có URL và không có checksum tham chiếu → N/A.
- **Output** Check theo bảng, điểm và checksum tham chiếu hoặc thông báo chưa đối chiếu.
- **Giới hạn** Phép tính chỉ so byte của tệp. Kết quả tương đương nội dung được bước nguồn có thể ghi riêng, nhưng check này vẫn dựa vào checksum. Trường `expected_sha` trong form được kiểm tra định dạng, chưa được scorer dùng thay cho `source_evidence.expected_sha`.

**Đối chiếu mã** [sources.py:113](../trust_workspace/sources.py#L113) · [model.py:239](../trust_workspace/model.py#L239)

**Mức hoàn thiện và độ chính xác** Một phần. So sánh checksum phù hợp với đồng nhất byte. Tệp có cùng nội dung nhưng khác thứ tự hoặc biểu diễn vẫn có thể nhận 0.

**Hướng cải thiện** Ghi phiên bản nguồn, thời điểm và phương pháp đối chiếu. Phân biệt byte match và tương đương nội dung theo khóa; báo UNKNOWN khi chưa có tham chiếu. Đánh giá độ tin cậy của nguồn tham chiếu riêng.

**Kiểm chứng đề xuất** Tệp đổi thứ tự dòng có thể khác checksum. Nếu đối chiếu nội dung tương đương, báo hai kết quả riêng và kiểm tra khóa duy nhất.

**Nguồn tham khảo** [DataQ](https://arxiv.org/abs/2307.15464) · [Aljumaili](https://doi.org/10.1108/VJIKMS-11-2015-0059)

### 6.4. Tổng hợp Provenance trước branch 8.2

Ba loại nhãn có trọng số ngang nhau trong chiều khi đều áp dụng. Các check cùng nhãn ở nhiều bảng chia đều trọng số của nhãn. Ví dụ URL 100, checksum 100, đối chiếu 0 cho một bảng → 66,67 điểm. Nếu đối chiếu UNKNOWN thì điểm chiều là 100 trên phần đã đo, coverage chiều khoảng 66,67%. Điểm cao trong trường hợp này cần đọc cùng coverage.

### 6.5. Provenance trên branch 8.2

**Mục đích** Chấm riêng độ tin cậy của định danh nguồn, định danh snapshot và đối chiếu nội dung. Checksum tự tạo vẫn được lưu để nhận diện tệp, nhưng không tự cộng điểm tin cậy.

- **Input** URL nguồn và trạng thái từ sources.verify; metadata nguồn, gồm ID version nếu có; tệp tham chiếu theo bảng, trạng thái matched/different/missing_reference, SHA-256 tham chiếu và kết quả tương đương theo khóa nếu đã chạy.
- **Pipeline** Scorer xác định nguồn có được xác minh hay không từ trạng thái metadata_only/compared. Snapshot dùng version nguồn nếu có, nếu không thì đo tỷ lệ bảng có checksum tham chiếu. Nội dung được so bằng checksum. Khi checksum khác, kết quả table_comparison=equivalent được chấp nhận là nội dung tương đương theo khóa. Kết quả nguồn không truy cập được giữ UNKNOWN.
- **Công thức** P = 0,30 × S + 0,30 × V + 0,40 × C, trong đó S là định danh nguồn đã xác minh, V là snapshot có định danh, C là nội dung khớp tham chiếu. Các check được đo theo tỷ lệ 0–100. Check cùng nhãn ở nhiều bảng chia đều trọng số nhóm. Check UNKNOWN giữ mẫu số coverage. Nguồn không khai báo được chấm 0 vì policy hiện coi provenance là áp dụng cho mọi dataset; không xác minh được do lỗi truy cập là UNKNOWN.
- **Output** Ba nhóm check trong Provenance, chi tiết lý do và tỷ lệ coverage. Checksum tệp gốc vẫn có trong profile để xác minh link và tham chiếu, nhưng không có check cộng điểm riêng.
- **Mức hoàn thiện** Đã tách URL khai báo khỏi trạng thái xác minh, dùng version/checksum tham chiếu cho snapshot và phân biệt byte match với content equivalent. Giới hạn hiện tại là chỉ nguồn mà sources.verify hỗ trợ. Nhận diện metadata/version có thể xác minh nguồn nhưng chưa đánh giá uy tín nhà phát hành. Policy chưa cho phép đánh dấu provenance không áp dụng theo loại dataset.
- **Kiểm thử đề xuất** Nguồn compared và checksum khớp phải cho S=100, V=100, C=100, P=100. Checksum khác nhưng table_comparison=equivalent phải cho C=100 và detail nêu tương đương theo khóa. Trạng thái different không equivalent phải cho C=0. Nguồn no_source phải cho S/V/C=0. Nguồn unavailable phải để các check cần bằng chứng là UNKNOWN, giảm coverage và khiến kết quả tổng chưa hoàn tất. Snapshot version metadata phải nhận diện được kể cả khi nội dung chưa tải được. Kiểm tra nhiều bảng để tổng trọng số C vẫn là 40%.

**Mã** [model.py](../trust_workspace/model.py) · [workflow.py](../trust_workspace/workflow.py) · [sources.py](../trust_workspace/sources.py) · [profiling.py](../trust_workspace/profiling.py)

**Nguồn thiết kế** [DataQ](https://arxiv.org/abs/2307.15464) · [W3C PROV](https://www.w3.org/TR/prov-overview/) · [Hướng phát triển](huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md)

## 7. Freshness

**Trọng số chung 10%.** Freshness tiếp tục nằm trong nhóm người dùng cung cấp policy/bằng chứng, nhưng branch 8.3 hỗ trợ công thức từ kỳ đến hạn hoặc tuổi dữ liệu.

### 7.1. Thời điểm cập nhật của nguồn

**Cách tính trước branch 8.3** Input là rating 0–100. Ngày nguồn hiển thị làm ngữ cảnh, không tính điểm.

- **Input** `label_ratings.freshness.last_updated` là số 0–100 do người dùng nhập. Giao diện có thể hiển thị ngày cập nhật từ metadata nguồn.
- **Pipeline** Giao diện gửi điểm, `validate_label_ratings` kiểm tra miền điểm, `manual_evaluation` tạo check từ số đó.
- **Công thức** Điểm check bằng đúng rating nhập vào.
- **Output** Check thủ công có điểm hoặc null nếu bỏ trống.
- **Ví dụ** Nhập 80 → check 80 điểm.

**Đối chiếu mã** [app.js:584](../trust_workspace/static/app.js#L584) · [model.py:128](../trust_workspace/model.py#L128) · [model.py:248](../trust_workspace/model.py#L248)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Ngày cập nhật chỉ là ngữ cảnh, điểm do người dùng nhập. Chưa chứng minh dữ liệu đến đúng lịch.

**Hướng cải thiện** Chọn lịch và thời hạn theo mục đích, ghi thời điểm dự kiến và thực tế. Tính tỷ lệ kỳ đúng hạn trong cửa sổ xác định. Khi thiếu lịch, giữ chưa đánh giá. Tham khảo timeliness của Pipino.

**Kiểm chứng đề xuất** 9/10 kỳ đúng hạn cho 90 điểm theo công thức đề xuất. Không suy ra điểm chỉ từ ngày cập nhật cuối.

**Nguồn tham khảo** [Pipino](https://doi.org/10.1145/505248.506010) · [Batini](https://doi.org/10.1145/1541880.1541883)

### 7.2. Khoảng ngày trong dữ liệu

**Cách tính trước branch 8.3** Người dùng nhập rating 0–100. Profiler hiển thị min/max của cột ngày nhưng scorer không dùng các giá trị đó để tính điểm.

- **Input** `label_ratings.freshness.date_range`. Giao diện có thể hiển thị min/max của các cột được gợi ý là thời gian.
- **Pipeline** Người dùng đọc ngữ cảnh và nhập điểm. Backend không tính điểm từ min/max.
- **Công thức** Điểm check bằng rating nhập vào.
- **Output** Check thủ công cho khoảng ngày.
- **Ví dụ** Nhập 100 → check 100 điểm.

**Đối chiếu mã** [profiling.py:244](../trust_workspace/profiling.py#L244) · [app.js:584](../trust_workspace/static/app.js#L584) · [model.py:248](../trust_workspace/model.py#L248)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Khoảng min/max chỉ cho biết biên quan sát, không chứng minh đủ dữ liệu trong khoảng cần dùng.

**Hướng cải thiện** Xác định khoảng thời gian nghiệp vụ và mức đầy đủ từng kỳ. Với snapshot lịch sử, đánh giá độ phù hợp kỳ yêu cầu; lịch cập nhật có thể không áp dụng theo policy.

**Kiểm chứng đề xuất** Dữ liệu có min/max đúng nhưng thiếu cả một tháng phải được phát hiện bằng kiểm tra từng kỳ.

**Nguồn tham khảo** [Cai và Zhu](https://doi.org/10.5334/dsj-2015-002) · [Batini](https://doi.org/10.1145/1541880.1541883)

### 7.3. Tổng hợp Freshness trước branch 8.3

Hai nhãn có trọng số bằng nhau. Ví dụ 80 và 100 → (80 + 100) / 2 = 90. Nếu chỉ nhập 80, điểm chiều trên phần đã nhập là 80 và coverage chiều là 50%. Điểm tổng dataset chưa được công bố khi còn check áp dụng thiếu điểm.

Các trường `freshness`, `fresh_due` và `fresh_ontime` được xác thực nếu có, nhưng chưa dùng để tính điểm Freshness. Dữ liệu snapshot tĩnh chưa tự chuyển check này thành N/A.

### 7.4. Freshness theo mode trên branch 8.3

- **Input** Mode freshness, cửa sổ kỳ cập nhật theo ngày, số kỳ dự kiến và đến đúng hạn; hoặc danh sách cột ngày/giờ chọn rõ theo bảng, thời hạn hữu ích V và hệ số suy giảm s. Rating date_range hiện có vẫn dùng cho snapshot tĩnh.
- **Pipeline** Mode periodic đọc due/ontime từ form và tính trực tiếp. Mode age tính tuổi riêng cho từng cột date/time được chọn, so observed_max của cột với profile.observed_at, rồi tính C theo ngày. Các check cột được tổng hợp đồng trọng số để ngày mới ở một bảng không che ngày cũ ở bảng khác. Mode static bỏ phép đo lịch và giữ rating khoảng ngày. Mode unknown dùng hai rating hiện tại để tương thích.
- **Công thức periodic** F = 100 × số_kỳ_đúng_hạn / số_kỳ_dự_kiến trong cửa sổ đã khai báo. Due bằng 0 là UNKNOWN.
- **Công thức age** F = 100 × max(0, 1 − C/V)^s, trong đó C là số ngày từ observed_max tới thời điểm profiling, V là thời hạn hữu ích dương và s là hệ số suy giảm dương. Tuổi âm được chặn về 0. Không tìm thấy ngày/giờ hoặc timestamp hợp lệ là UNKNOWN.
- **Output** Một check Freshness cho mode periodic hoặc age. Snapshot tĩnh có một check rating khoảng ngày áp dụng, còn check lịch được đánh dấu N/A. Mode unknown giữ hai rating cũ và cách tổng hợp bằng nhau.
- **Mức hoàn thiện** Công thức và luồng UI/backend đã nối. Mode periodic vẫn dựa vào số kỳ người dùng khai báo, chưa lấy lịch giao nhận từ scheduler. Mode age lấy ngày mới nhất tự động nhưng không xác minh timezone/ý nghĩa cột nghiệp vụ, và V/s do người dùng chọn. Snapshot tĩnh vẫn là rating thủ công.
- **Kiểm thử đề xuất** 9/10 kỳ đúng hạn trong 90 ngày cho 90. Due=0 phải UNKNOWN. Với tuổi dữ liệu C=5 ngày, V=10 ngày, s=1 thì điểm 50; s=2 thì 25. C≥V phải ra 0. Không chọn cột ngày phải UNKNOWN. Kiểm thử nhiều bảng để xác nhận ngày mới của một bảng không che tuổi lớn của bảng kia. Mode static chỉ tính rating date_range. Mode unknown giữ trung bình hai rating cũ. Kiểm tra ontime không vượt due, V/s phải hữu hạn dương, và so sánh lịch sử phải không comparable khi đổi mode, cửa sổ, V hoặc s.

**Mã** [model.py](../trust_workspace/model.py) · [app.js](../trust_workspace/static/app.js) · [workflow.py](../trust_workspace/workflow.py) · [profiling.py](../trust_workspace/profiling.py)

**Giới hạn vận hành** Freshness được tính trong nhóm điểm manual vì policy và số kỳ/V/s do người dùng cung cấp. Điểm trong mode periodic/age là phép tính xác định từ input, không phải xác minh độc lập rằng lịch hoặc policy được khai báo là đúng.

## 8. Security

**Trọng số chung 10%.** Đây là điểm đánh giá quản trị do người dùng nhập.

### 8.1. Nhãn metadata uniform access

- **Input** `label_ratings.security.uniform_access`, số 0–100. Giao diện hiển thị thông tin quan sát được nếu profile có dữ liệu ngữ cảnh.
- **Pipeline** Người dùng nhập rating, backend kiểm tra khoảng điểm, sau đó tạo một check thủ công.
- **Công thức** Điểm Security bằng rating của nhãn này.
- **Output** Điểm chiều bằng rating nếu có, null nếu thiếu. Coverage chiều là 100% khi có rating và 0% khi thiếu.
- **Ví dụ** Nhập 70 → Security = 70.
- **Giới hạn** Metadata trên giao diện không tự chuyển thành điểm. Rating không chứng minh toàn bộ yêu cầu bảo vệ dữ liệu đã được xác minh.

**Đối chiếu mã** [model.py:13](../trust_workspace/model.py#L13) · [model.py:248](../trust_workspace/model.py#L248) · [app.js:614](../trust_workspace/static/app.js#L614)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Điểm là rating do người dùng nhập. Chưa thể kết luận mức độ đầy đủ của đánh giá từ một nhãn.

**Hướng cải thiện** Định nghĩa phạm vi đánh giá, nguồn xác nhận và thời hạn bằng chứng. Chuyển kết luận đã được người có thẩm quyền xác nhận thành điểm theo rubric. Giữ UNKNOWN khi thiếu bằng chứng.

**Kiểm chứng đề xuất** Kiểm tra ở mức scoring rằng thiếu xác nhận không tự nhận 100 điểm. Không suy rộng kết luận ngoài phạm vi được xác nhận.

**Nguồn tham khảo** [Agarwal](https://doi.org/10.29284/6tsm3010) · [Mohammed](https://arxiv.org/abs/2403.00526)

## 9. Access compliance

**Trọng số chung 10%.** Hai nhãn thủ công tham gia tính điểm.

### 9.1. Nhãn bucket IAM

- **Input** `label_ratings.access.bucket_iam`, số 0–100 do người dùng nhập.
- **Pipeline** Giao diện hiển thị thông tin quan sát được nếu có. Scorer lấy rating đã được kiểm tra miền giá trị.
- **Công thức** Điểm check bằng rating.
- **Output** Một check thủ công hoặc null nếu chưa nhập.
- **Ví dụ** Nhập 80 → 80 điểm.

**Đối chiếu mã** [model.py:13](../trust_workspace/model.py#L13) · [model.py:248](../trust_workspace/model.py#L248) · [app.js:614](../trust_workspace/static/app.js#L614)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Rating của nhãn này là ý kiến người dùng. Metadata hiển thị chỉ hỗ trợ diễn giải.

**Hướng cải thiện** Chốt phạm vi yêu cầu sử dụng, ghi kết luận có nguồn và thời điểm xác nhận. Dùng rubric có mức điểm rõ ràng và giữ chưa đánh giá khi chưa có kết luận.

**Kiểm chứng đề xuất** Kiểm tra scorer sử dụng đúng kết luận đã xác nhận và giữ null khi chưa có kết luận.

**Nguồn tham khảo** [Agarwal](https://doi.org/10.29284/6tsm3010) · [Cai và Zhu](https://doi.org/10.5334/dsj-2015-002)

### 9.2. Giấy phép dữ liệu

- **Input** `label_ratings.access.license`, số 0–100. Giao diện có thể hiển thị tên giấy phép từ metadata nguồn.
- **Pipeline** Rating được gửi cùng form, kiểm tra và chuyển thành check.
- **Công thức** Điểm check bằng rating, chưa được suy ra từ tên giấy phép.
- **Output** Một check thủ công hoặc null.
- **Ví dụ** Nhập 90 → 90 điểm.

**Đối chiếu mã** [app.js:584](../trust_workspace/static/app.js#L584) · [model.py:248](../trust_workspace/model.py#L248)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Tên giấy phép hiển thị trên giao diện không quyết định rating và chưa chứng minh mục đích sử dụng được phép.

**Hướng cải thiện** Lưu giấy phép, mục đích và kết luận của người phụ trách. Gắn kết quả với đúng phiên bản dữ liệu, xử lý trường hợp thiếu hoặc chưa rõ bằng UNKNOWN.

**Kiểm chứng đề xuất** Một giấy phép chưa được đối chiếu với mục đích không được tự cho điểm đạt.

**Nguồn tham khảo** [DataQ](https://arxiv.org/abs/2307.15464) · [Batini](https://doi.org/10.1145/1541880.1541883)

### 9.3. Tổng hợp Access compliance

Điểm chiều là trung bình các rating đã nhập. Hai rating 80 và 90 → 85. Nếu thiếu một nhãn thì coverage chiều là 50%; việc thiếu vẫn ảnh hưởng trạng thái hoàn tất của dataset. Điểm này là nhận định người dùng trong phạm vi hai nhãn.

### 9.4. Rà soát giấy phép trên branch 8.4

**Phạm vi** Bổ sung cách lưu kết luận rà soát giấy phép gắn với mục đích và tham chiếu bằng chứng. Hệ thống không tự kết luận điều khoản giấy phép có cho phép mục đích sử dụng hay không. Nhãn bucket IAM ở 9.1 giữ nguyên cách chấm hiện tại.

- **Input** Tên giấy phép nguồn nếu có, mục đích sử dụng đã khai báo, trạng thái rà soát do người đánh giá chọn và tham chiếu tới điều khoản, bản ghi rà soát hoặc bằng chứng tương đương. Rating giấy phép cũ vẫn được hỗ trợ khi trạng thái là unknown.
- **Pipeline** Giao diện hiển thị giấy phép nguồn làm ngữ cảnh. Người dùng ghi nhận kết luận pass, fail hoặc not_applicable cùng tham chiếu bắt buộc. Backend xác thực trạng thái và tham chiếu, rồi tạo check cho nhãn license. UNKNOWN không có kết luận dùng rating cũ nếu có, nếu không thì score null.
- **Công thức** pass = 100, fail = 0, not_applicable loại check khỏi mẫu số, unknown dùng rating 0–100 cũ hoặc null. Tham chiếu thiếu ở trạng thái kết luận bị từ chối khi validate.
- **Output** Check giấy phép có điểm, trạng thái không áp dụng hoặc chưa có điểm, cùng detail của kết luận và tham chiếu. Điểm Access vẫn tổng hợp với nhãn bucket IAM theo cách hiện tại. Nếu license là N/A, trọng số Access còn lại được chuẩn hóa theo quy tắc summarize.
- **Mức hoàn thiện** Đã lưu kết luận có tham chiếu và gắn với version/form được lưu. Đây là attestation của người rà soát, chưa kiểm tra tính xác thực của tài liệu tham chiếu, chưa đối chiếu điều khoản tự động và chưa xác minh quyền của người rà soát. Metadata licenseName chỉ làm ngữ cảnh.
- **Kiểm thử đề xuất** pass với tham chiếu cho 100, fail có tham chiếu cho 0. Thiếu ref ở pass/fail/not_applicable phải bị validate từ chối. not_applicable phải bị loại khỏi mẫu số. unknown không có rating phải null, có rating cũ thì dùng rating đó. Thay đổi tham chiếu phải được lưu trong evidence của run. Kiểm tra giữ nguyên kết quả bucket IAM khi chỉ đổi trạng thái license.

**Mã** [model.py](../trust_workspace/model.py) · [app.js](../trust_workspace/static/app.js) · [sources.py](../trust_workspace/sources.py) · [workflow.py](../trust_workspace/workflow.py)

**Giới hạn** Đánh giá tương thích giấy phép với mục đích vẫn cần người chịu trách nhiệm xem điều khoản và ghi bằng chứng. Điểm hệ thống phản ánh kết luận được ghi, không thay cho kết luận pháp lý.

## 10. Ownership

**Trọng số chung 5%.** Hai nhãn thủ công tham gia tính điểm.

### 10.1. Đơn vị phát hành

- **Input** `label_ratings.ownership.publisher`. Giao diện có thể hiển thị thông tin đơn vị phát hành từ nguồn.
- **Pipeline** Người dùng nhập điểm, scorer dùng số đã nhập sau khi validate.
- **Công thức** Điểm check bằng rating.
- **Output** Điểm 0–100 hoặc null.
- **Ví dụ** Nhập 100 → 100 điểm.

**Đối chiếu mã** [app.js:584](../trust_workspace/static/app.js#L584) · [model.py:248](../trust_workspace/model.py#L248)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Đơn vị phát hành và chủ sở hữu có thể khác nhau. Rating chưa được xác minh bằng định danh người chịu trách nhiệm.

**Hướng cải thiện** Tách publisher và owner, ghi nguồn xác nhận vai trò, thời điểm và phạm vi. Chấm tỷ lệ yêu cầu ownership đã được xác nhận theo rubric.

**Kiểm chứng đề xuất** Có publisher nhưng chưa xác định owner thì phần ownership tương ứng vẫn chưa đánh giá.

**Nguồn tham khảo** [Agarwal](https://doi.org/10.29284/6tsm3010) · [Mohammed](https://arxiv.org/abs/2403.00526)

### 10.2. Chủ sở hữu và kênh liên hệ

- **Input** `label_ratings.ownership.owner_contact`. Trường `owner` và `contact` được hiển thị làm ngữ cảnh.
- **Pipeline** Người dùng nhập rating độc lập với chuỗi chủ sở hữu và liên hệ. Backend không tự chấm dựa vào việc hai trường có giá trị.
- **Công thức** Điểm check bằng rating.
- **Output** Điểm hoặc null cho nhãn chủ sở hữu.
- **Ví dụ** Nhập 80 → 80 điểm.

**Đối chiếu mã** [model.py:44](../trust_workspace/model.py#L44) · [app.js:614](../trust_workspace/static/app.js#L614) · [model.py:248](../trust_workspace/model.py#L248)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Có tên và liên hệ chưa xác nhận trách nhiệm hoặc hiệu lực. Rating được nhập độc lập.

**Hướng cải thiện** Ghi vai trò, kênh liên hệ và thời điểm xác nhận. Dùng rubric 50/30/20 cho định danh, liên hệ và hiệu lực nếu nhóm duyệt. Đây là vector thử nghiệm.

**Kiểm chứng đề xuất** Có owner và liên hệ được xác nhận nhưng thiếu bằng chứng hiệu lực phải giảm coverage theo trọng số đã chọn.

**Nguồn tham khảo** [Agarwal](https://doi.org/10.29284/6tsm3010) · [Pipino](https://doi.org/10.1145/505248.506010)

### 10.3. Tổng hợp Ownership

Hai nhãn bằng trọng số. 100 và 80 → 90 điểm. Nếu cả hai thiếu thì điểm chiều null và coverage 0%.

### 10.4. Ownership có xác nhận và thời hạn trên branch 8.5

Phần 10.1–10.3 mô tả cách tính trước thay đổi. Trên branch này, publisher và owner/contact vẫn là rating do người dùng nhập; check thứ ba ghi nhận xác nhận chủ sở hữu có tham chiếu và còn hiệu lực.

- **Input** `owner`, `contact`, `label_ratings.ownership.publisher`, `label_ratings.ownership.owner_contact`, `owner_review.state/ref` và `owner_reviewed_at`. Trạng thái xác nhận gồm `unknown`, `pass`, `fail`. Khi chọn `pass` hoặc `fail`, cần có tham chiếu và ngày rà soát hợp lệ theo `YYYY-MM-DD`; ngày tương lai bị từ chối.
- **Pipeline** UI thu thập thông tin chủ sở hữu/liên hệ và kết luận rà soát. Backend `validate` kiểm tra định dạng, trạng thái, tham chiếu và ngày. `manual_evaluation` tạo ba check Ownership, rồi `summarize` tổng hợp check theo trọng số. Metadata chỉ cung cấp ngữ cảnh: chuỗi owner/contact hiện chưa được xác thực tự động với danh tính bên ngoài.
- **Trọng số check** Đơn vị phát hành 50%, chủ sở hữu và kênh liên hệ 30%, xác nhận chủ sở hữu còn hiệu lực 20% trong chiều Ownership. Trọng số chiều Ownership vẫn là 5% theo domain baseline.
- **Công thức xác nhận** `pass` và tuổi ngày rà soát không quá 365 ngày → 100; `fail` → 0; `pass` quá 365 ngày → 0; `unknown` → null. Điểm chiều là trung bình có trọng số trên các check có điểm; check null không được đưa vào mẫu số, do đó coverage thể hiện phần đã có dữ liệu. Ngưỡng 365 ngày là lựa chọn vận hành ban đầu của dự án, chưa được hiệu chỉnh thực nghiệm theo ngành.
- **Output** Ba check có nhãn, điểm, trọng số, detail về tham chiếu và tuổi bằng ngày; điểm Ownership 0–100, coverage và trạng thái tổng hợp theo cơ chế chung. Tham chiếu được lưu trong evidence của lần đánh giá.
- **Ví dụ** Publisher 100, owner/contact 80, xác nhận pass 30 ngày tuổi → `(100×0.50 + 80×0.30 + 100×0.20) = 94`. Nếu xác nhận unknown, hai check còn lại tạo điểm `92.5` trên phần coverage `80%` của chiều Ownership.

**Đối chiếu mã** [model.py](../trust_workspace/model.py) · [app.js](../trust_workspace/static/app.js) · [workflow.py](../trust_workspace/workflow.py)

**Mức hoàn thiện và độ chính xác** Đã hoàn thiện luồng thu thập, validation và scoring có trọng số cho phiên bản hiện tại. Điểm phản ánh rating của người dùng và trạng thái rà soát đã khai báo; hệ thống chưa xác minh tổ chức, địa chỉ liên hệ hay tính xác thực của tài liệu tham chiếu. Ngày rà soát được dùng như proxy cho tính cập nhật, không chứng minh quyền sở hữu đang còn đúng.

**Hướng phát triển** Chuẩn hóa loại bằng chứng và định danh tổ chức; phân biệt owner pháp lý, steward vận hành và contact; cho phép chính sách thời hạn khác nhau theo domain; lưu người rà soát và lịch sử thay đổi có audit trail. Khi tích hợp catalog/identity provider, chuyển check publisher và owner/contact sang xác minh có nguồn thay vì rating tự khai.

**Kiểm thử đề xuất** (1) unknown không cần ngày/ref và tạo check null; (2) pass/fail thiếu ngày hoặc ref bị validate từ chối; (3) ngày tương lai và ngày sai định dạng bị từ chối; (4) pass trong ngưỡng cho 100, fail cho 0, pass quá 365 ngày cho 0; (5) xác nhận đổi trạng thái không làm đổi hai rating publisher/owner-contact; (6) tổng hợp kiểm tra đúng trọng số 50/30/20 và coverage khi một check null; (7) xác nhận tham chiếu/ngày được lưu trong evidence.

**Nguồn tham khảo** [The Five Facets of Data Quality Assessment](https://arxiv.org/abs/2403.00526) · [A Survey on Data Quality Dimensions and Tools for Machine Learning](https://arxiv.org/abs/2406.19614)

## 11. Documentation

**Trọng số chung 5%.** Đây là chiều tự động, gồm hai loại check.

### 11.1. Có tệp tài liệu hoặc mô tả nguồn

- **Input** `profile.documentation_files` và `source_verification.metadata.subtitle`.
- **Pipeline** Worker ghi nhận tệp tài liệu được nhận diện khi mở dữ liệu và metadata nguồn nếu lấy được. Scorer kiểm tra có ít nhất một trong hai.
- **Công thức** Có tệp hoặc subtitle → 100, không có → 0.
- **Output** Một check cấp dataset, detail chứa tên tài liệu, mô tả hoặc thông báo thiếu.
- **Giới hạn** Chưa đánh giá nội dung tài liệu có mô tả đúng schema hay không.

**Đối chiếu mã** [profiling.py:52](../trust_workspace/profiling.py#L52) · [model.py:220](../trust_workspace/model.py#L220)

**Mức hoàn thiện và độ chính xác** Hạn chế. Kiểm tra có tệp hoặc mô tả nguồn, chưa xác minh nội dung hay tính cập nhật của tài liệu.

**Hướng cải thiện** Đánh giá checklist mục đích, nghĩa cột, đơn vị và giới hạn theo phiên bản. Giữ việc có file làm tín hiệu riêng. Tham khảo cách DataQ đánh giá metadata.

**Kiểm chứng đề xuất** Tệp rỗng nội dung mô tả không được tự nhận đủ điểm tài liệu theo rubric mới.

**Nguồn tham khảo** [DataQ](https://arxiv.org/abs/2307.15464) · [Pipino](https://doi.org/10.1145/505248.506010)

### 11.2. Cột có tên và kiểu gợi ý

- **Input** Danh sách cột trong mỗi bảng, các trường `name` và `suggested_type`.
- **Pipeline** Profiler gợi ý kiểu từ biểu diễn quan sát. Scorer đếm cột có cả tên và kiểu gợi ý.
- **Công thức** `100 × số cột có tên và kiểu / tổng số cột`.
- **Output** Một check mỗi bảng, kèm số cột đạt.
- **Ví dụ** 8/10 cột có đủ → 80 điểm.
- **Giới hạn** Kiểu gợi ý thường có giá trị mặc định text. Check này chưa đo mô tả ý nghĩa cột hoặc đơn vị nghiệp vụ.

**Đối chiếu mã** [profiling.py:234](../trust_workspace/profiling.py#L234) · [model.py:231](../trust_workspace/model.py#L231)

**Mức hoàn thiện và độ chính xác** Hạn chế. Tên và kiểu gợi ý thường có sẵn từ profiling nên điểm dễ gần 100. Đây là độ đầy đủ metadata kỹ thuật rất hẹp.

**Hướng cải thiện** Đối chiếu mô tả cột với schema và yêu cầu nghiệp vụ. Mỗi mục cần có bằng chứng, trạng thái và phiên bản. Giữ kiểu suy ra như gợi ý.

**Kiểm chứng đề xuất** Với 10 cột bắt buộc mô tả và 8 mô tả được xác nhận, điểm checklist đề xuất là 80.

**Nguồn tham khảo** [Aljumaili](https://doi.org/10.1108/VJIKMS-11-2015-0059) · [DataQ](https://arxiv.org/abs/2307.15464)

### 11.3. Tổng hợp Documentation

Ở cấp dataset, hai loại nhãn có trọng số ngang nhau nếu áp dụng. Điểm nhãn cột là trung bình check của các bảng. Ví dụ một check tài liệu 100 và trung bình các bảng 90 → Documentation = 95. Ở cấp bảng, phần documentation trong report bảng chỉ dùng check tên và kiểu cột.

### 11.4. Checklist tài liệu đối chiếu với schema trên branch 8.6

Các mục 11.1–11.3 giữ nguyên cách tính tự động trước thay đổi. Branch 8.6 thêm checklist có bằng chứng để bù phần hệ thống chỉ biết tài liệu có tồn tại, chưa biết tài liệu có đủ nội dung và khớp schema hay không.

- **Input** `documentation_review` gồm năm mục: `purpose` (mục đích/phạm vi), `column_meaning` (ý nghĩa cột), `units` (đơn vị/định dạng), `keys` (khóa/quan hệ), `constraints` (quy tắc/giới hạn/giả định). Mỗi mục nhận trạng thái `unknown`, `pass`, `fail` hoặc `not_applicable`, kèm tham chiếu hoặc lý do. Với mọi trạng thái đã kết luận, tham chiếu là bắt buộc.
- **Pipeline** Người đánh giá đối chiếu tài liệu với schema và ghi trạng thái cùng vị trí tài liệu, URL hoặc lý do không áp dụng. Backend validate đúng tập mục, trạng thái và tham chiếu. Scorer thêm các check checklist vào chiều Documentation; các check cũ về tồn tại tài liệu/mô tả nguồn và tên/kiểu cột vẫn được giữ.
- **Công thức từng mục** `pass → 100`, `fail → 0`, `unknown → null`, `not_applicable → N/A` và bị loại khỏi mẫu số. Năm mục checklist có trọng số bằng nhau trong nhóm checklist; các nhóm “tài liệu tồn tại”, “schema cột”, “checklist” được tổng hợp ngang nhau. Vì vậy mỗi nhóm đóng góp một phần ba trọng số Documentation khi áp dụng.
- **Output** Các check checklist lưu nhãn, điểm, trạng thái, detail và tham chiếu. Điểm Documentation được chuẩn hóa trên các check có điểm; coverage giảm khi mục còn unknown. Nếu có mục áp dụng nhưng unknown, chiều này chưa complete và có thể làm điểm dataset ở trạng thái provisional.
- **Ví dụ** `purpose=pass`, `column_meaning=pass`, `units=not_applicable`, `keys=fail`, `constraints=unknown`: checklist = `(100+100+0)/3 = 66,67`, coverage checklist = `3/4 = 75%`. N/A không nằm trong mẫu số; unknown nằm trong mẫu số nhưng chưa đóng góp điểm. Điểm Documentation cuối còn kết hợp với hai nhóm check cũ theo trọng số bằng nhau.

**Đối chiếu mã** [model.py](../trust_workspace/model.py) · [app.js](../trust_workspace/static/app.js) · [profiling.py](../trust_workspace/profiling.py) · [workflow.py](../trust_workspace/workflow.py)

**Mức hoàn thiện và độ chính xác** Đã có form, validation, lưu bằng chứng và điểm theo checklist cho phiên bản hiện tại. Hai check cũ vẫn được tính; checklist đo mức đầy đủ theo năm mục đã định nghĩa. Kết luận checklist do người đánh giá nhập, chưa được NLP hay parser xác minh nội dung tài liệu. Một tham chiếu hợp lệ về cú pháp không chứng minh tài liệu đúng; mục nghĩa cột cũng chưa được chấm từng cột riêng.

**Hướng phát triển** Chuyển `column_meaning` thành coverage theo từng cột; gắn mỗi mục với bảng/schema version và vị trí cụ thể trong tài liệu; phân biệt tài liệu do owner phê duyệt với tài liệu nháp; bổ sung lịch sử thay đổi. Sau đó có thể dùng parser để trích xuất ứng viên và yêu cầu người chịu trách nhiệm xác nhận, tránh tự động coi văn bản tìm thấy là bằng chứng đúng.

**Kiểm thử đề xuất** (1) thiếu mục hoặc key lạ bị từ chối; (2) trạng thái ngoài danh sách, ref quá dài hoặc ref rỗng ở trạng thái kết luận bị từ chối; (3) pass/fail/unknown/N/A ánh xạ đúng lần lượt 100/0/null/N/A; (4) N/A không tính vào mẫu số, unknown làm giảm coverage; (5) tính đúng trung bình checklist và tổng hợp ba nhóm ngang nhau; (6) kiểm tra hai check cũ vẫn giữ điểm; (7) evidence của run lưu lại trạng thái và tham chiếu từng mục.

**Nguồn tham khảo** [The Five Facets of Data Quality Assessment](https://arxiv.org/abs/2403.00526) · [Framework to Automatically Determine the Quality of Open Data Catalogs](https://arxiv.org/abs/2307.15464) · [W3C PROV](https://www.w3.org/TR/prov-overview/)

## 12. Incident history

**Trọng số chung 10%.** Đây là chiều thủ công.

### 12.1. Nhãn bảng liên quan đến sự cố

- **Input** `label_ratings.incidents.incident_tables`, số 0–100 do người dùng nhập.
- **Pipeline** Giao diện có thể gợi ý bảng có tên liên quan đến sự cố. Người dùng nhập rating, backend kiểm tra và dùng số đó.
- **Công thức** Điểm Incident history bằng rating của nhãn duy nhất.
- **Output** Điểm 0–100 hoặc null.
- **Ví dụ** Nhập 60 → Incident history = 60.
- **Giới hạn** Tên bảng không chứng minh mức độ sự cố. Các trường `minor`, `medium`, `severe` và số đang mở được validate nếu có, nhưng chưa tham gia công thức phạt. Chưa có cửa sổ 90 ngày trong scorer hiện tại.

**Đối chiếu mã** [app.js:584](../trust_workspace/static/app.js#L584) · [model.py:44](../trust_workspace/model.py#L44) · [model.py:248](../trust_workspace/model.py#L248)

**Mức hoàn thiện và độ chính xác** Chưa tự động. Rating không được tính từ số lượng hay mức độ sự cố. Tên bảng chỉ là gợi ý ngữ cảnh.

**Hướng cải thiện** Ghi sự cố theo ID, phạm vi, thời điểm biết, mức độ và trạng thái. Chỉ chấm khi sổ bao phủ cửa sổ đánh giá. Thử công thức phạt 90 ngày trong tài liệu thiết kế và kiểm tra độ nhạy.

**Kiểm chứng đề xuất** Không có sự cố trong sổ đầy đủ có thể nhận 100. Thiếu sổ phải UNKNOWN. Sự cố trùng ID chỉ tính một lần.

**Nguồn tham khảo** [Agarwal](https://doi.org/10.29284/6tsm3010) · [Batini](https://doi.org/10.1145/1541880.1541883) · [AVH](https://arxiv.org/abs/2306.02421)

### 12.4. Incident register theo cửa sổ và mức độ trên branch 8.7

Các mục 12.1–12.3 giữ mô tả rating thủ công trước thay đổi. Branch 8.7 thêm cách tính từ danh sách sự cố có ID và xác nhận độ bao phủ sổ. Rating bảng liên quan vẫn dùng làm fallback khi chưa chọn cách chấm từ register.

- **Input** `incident_log.state/ref` xác nhận độ bao phủ (`unknown`, `pass`, `fail`); `incident_window_days` mặc định 90; `incident_as_of` là ngày chốt; `incident_records[]` gồm `id`, `severity` (`minor/medium/severe`), `status` (`open/closed`), `occurred_at`, `known_at`, `scope`. Khi người dùng xác nhận pass/fail, cần tham chiếu. ID không rỗng và duy nhất không phân biệt hoa thường. Ngày dùng định dạng `YYYY-MM-DD`, không được ở tương lai; ngày biết không được trước ngày xảy ra.
- **Pipeline** UI thu thập tình trạng bao phủ và các bản ghi. Backend xác thực schema, ngày và ID trùng. Nếu `incident_log.state=pass`, scorer lọc bản ghi có ngày xảy ra trong cửa sổ tính cả hai đầu và `known_at ≤ incident_as_of`, tính phạt theo severity/trạng thái rồi tạo một check. `fail` nghĩa là sổ chưa bao phủ đủ nên điểm là null; `unknown` dùng rating cũ nếu có, nếu không thì null. Cửa sổ được đưa vào policy so sánh run.
- **Công thức** Nhẹ = 5, vừa = 15, nghiêm trọng = 30 điểm phạt; sự cố đang mở nhân 1,5. `I = max(0, 100 − Σ penalty_i)`. Sự cố đã đóng dùng hệ số 1. Chỉ bản ghi trong cửa sổ và đã được biết tại ngày chốt được tính. ID trùng bị từ chối thay vì đếm lặp.
- **Output** Một check cấp dataset có điểm 0–100 hoặc null, số sự cố tính vào, cửa sổ, tổng phạt, tối đa 100 ID đầu trong detail và tham chiếu xác nhận. Toàn bộ register vẫn nằm trong evidence đã lưu. Nếu sổ pass và không có sự cố thuộc cửa sổ → 100; thiếu xác nhận độ bao phủ → chưa có điểm và có thể làm dataset provisional.
- **Ví dụ** Cửa sổ pass có một sự cố nhẹ đã đóng (5), một sự cố vừa đang mở (22,5) và một sự cố nghiêm trọng đã đóng (30): `I=max(0,100−57,5)=42,5`. Sự cố ngoài cửa sổ hoặc chỉ được biết sau ngày chốt không bị tính vào snapshot đó.

**Đối chiếu mã** [model.py](../trust_workspace/model.py) · [app.js](../trust_workspace/static/app.js) · [workflow.py](../trust_workspace/workflow.py)

**Mức hoàn thiện và độ chính xác** Đã có register có cấu trúc, validation ID/ngày, xác nhận độ bao phủ, cửa sổ cố định, công thức phân biệt mức độ/trạng thái và detail phục vụ truy vết. Điểm phụ thuộc độ đúng của phân loại mức độ, trạng thái, thời điểm biết và tuyên bố bao phủ do người dùng nhập. Chưa có ingestion từ hệ thống incident management, kiểm chứng độc lập tính đầy đủ hay chính sách riêng theo domain. Các trường đếm cũ `minor/medium/severe/open_*` vẫn được validate nhưng không tham gia công thức mới.

**Hướng phát triển** Kết nối incident register thật và lưu người ghi nhận, người xác minh, timestamp bất biến cùng bảng/dataset bị ảnh hưởng; dùng taxonomy severity thống nhất; cấu hình mức phạt/cửa sổ theo domain; đo độ nhạy trên dữ liệu sự cố thực và báo riêng sự cố nghiêm trọng còn mở. Cần giữ nhãn sự cố thật tách biệt với lỗi gieo để tránh tuyên bố hiệu quả dựa trên dữ liệu tổng hợp.

**Kiểm thử đề xuất** (1) cửa sổ không có incident và sổ pass → 100; (2) minor/medium/severe đóng trừ 5/15/30; (3) open nhân 1,5 và tổng phạt chặn dưới tại 0; (4) sự cố ngoài cửa sổ hoặc known_at sau ngày chốt bị loại; (5) ID trùng kể cả khác hoa thường bị từ chối; (6) fail/unknown không biến sổ thiếu thành điểm 100; (7) thiếu ref, ngày sai/tương lai, ngày biết trước ngày xảy ra và mức độ sai bị từ chối; (8) thay đổi cửa sổ làm hai run không comparable; (9) check cũ và rating fallback vẫn hoạt động khi chưa xác nhận register.

**Nguồn tham khảo** [Auto-Validate by-History](https://arxiv.org/abs/2306.02421) · [A survey on concept drift adaptation](https://doi.org/10.1145/2523813)

## 13. Ví dụ tính trọn một dataset

Ví dụ giả định dùng domain `other`, tất cả check áp dụng đều có điểm và mỗi chiều tự động có đủ loại nhãn nêu dưới đây.

| Chiều | Điểm | Trọng số |
|---|---:|---:|
| Quality | 97,39 | 30% |
| Lineage | 100 | 10% |
| Provenance | 100 | 10% |
| Freshness | 90 | 10% |
| Security | 70 | 10% |
| Access compliance | 85 | 10% |
| Ownership | 90 | 5% |
| Documentation | 100 | 5% |
| Incident history | 60 | 10% |

Quality từ C=96, V=98, U=99, R=97, B=N/A. Chuẩn hóa theo tổng trọng số áp dụng 0,90, nên Q=(0,30×96 + 0,25×98 + 0,20×99 + 0,15×97)/0,90=97,39. Các chiều khác dùng công thức và ví dụ đã mô tả.

~~~text
Automatic = (30×97,39 + 10×100 + 10×100 + 5×100) / 55
          = 98,58 sau làm tròn
Manual    = (10×90 + 10×70 + 10×85 + 5×90 + 10×60) / 45
          = 77,78 sau làm tròn
Dataset   = (98,58×55 + 77,78×45) / 100
          = 89,22
Coverage  = 100%
~~~

Đây là ví dụ tính tay. Kết quả thực tế còn phụ thuộc check N/A, check chưa có điểm, domain và khóa được xác nhận.

## 14. Trường hợp thiếu điểm và trạng thái chặn

- Nếu một rating thủ công bỏ trống, check tương ứng có score null. Nhóm manual chưa complete.
- Nếu có URL nhưng thiếu checksum tham chiếu, check đối chiếu có thể là null và làm nhóm automatic chưa complete.
- Khi một trong hai nhóm chưa complete, `dataset.score` là null và trạng thái thường là `provisional`. Điểm từng chiều có thể vẫn hiển thị trong kết quả.
- Nếu khóa người dùng xác nhận có dòng thiếu hoặc trùng, `blockers` ghi tên bảng và trạng thái là `blocked`. Trạng thái này ưu tiên hơn `provisional` và `assessed`.
- Nếu không có blocker và cả hai nhóm hoàn tất, trạng thái là `assessed`. Trạng thái này phản ánh điều kiện hoàn tất của scorer hiện tại.

## 15. Trường form chưa điều khiển điểm đầy đủ

| Trường | Hành vi hiện tại |
|---|---|
| `required` | Dùng làm mẫu số và phạm vi completeness của Quality |
| `key` | Dùng cho uniqueness theo cột hoặc khóa Olist, đồng thời phát hiện blocker |
| `check_refs`, `check_validity` | Điều khiển áp dụng phép đo; bật nhưng không có rule/kết quả sẽ là chưa đánh giá |
| `weight` của bảng | Validate khoảng giá trị, chưa dùng trong tổng hợp Quality |
| `source`, `snapshot` | Lưu hoặc xác thực form, chưa trực tiếp tạo điểm provenance |
| `license_review` | Lưu trạng thái rà soát giấy phép và tham chiếu; không tự diễn giải điều khoản |
| `owner_review`, `owner_reviewed_at` | Ownership dùng trạng thái, tham chiếu và ngày rà soát để chấm check hiệu lực; ngưỡng hiện tại là 365 ngày |
| `documentation_review` | Lưu trạng thái, điểm và tham chiếu cho năm mục checklist Documentation; kết luận do người đánh giá nhập |
| Các trường xác nhận khác có `state` và `ref` | Validate tham chiếu cho kết luận pass/fail, chưa dùng trực tiếp thay rating |
| `freshness`, `fresh_window_days`, `fresh_due`, `fresh_ontime` | Freshness dùng mode periodic để tính tỷ lệ đúng hạn; số kỳ vẫn do người dùng khai báo |
| `fresh_date_columns`, `fresh_valid_days`, `fresh_decay` | Dùng trong mode age; hệ thống chưa tự xác nhận cột đại diện hay thời hạn hữu ích |
| `incident_log`, `incident_records`, `incident_window_days`, `incident_as_of` | Sổ đã xác nhận được khử trùng theo ID, lọc theo cửa sổ/ngày biết và chấm phạt theo severity/trạng thái |
| `purpose` | Lưu mục đích, chưa tự tạo bộ trọng số hoặc quy tắc riêng theo mục đích |

## 16. Cách đọc kết quả

Điểm 0–100 hiện là điểm tổng hợp theo quy tắc và rating đã nhập. Coverage thể hiện phần trọng số có điểm theo cơ chế tổng hợp hiện tại. Coverage chưa phản ánh độ tin cậy thống kê của mẫu dữ liệu.

Để xem phương án cải tiến và thứ tự triển khai, đọc [thiết kế](huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md) và [task list](task%20list.md).


### Ví dụ bỏ trống một nhãn

Giữ nguyên ví dụ trên, bỏ điểm Freshness cho nhãn khoảng ngày 100. Nhãn thời điểm cập nhật vẫn là 80. Điểm Freshness trên phần có dữ liệu là 80 và coverage chiều là 50%.

Với domain other, thiếu một nửa chiều Freshness tương ứng thiếu 5% trọng số tổng. Coverage dataset khoảng 95%. Điểm dataset hiện trả null và trạng thái provisional nếu không có blocker. Hệ thống chưa xuất điểm tạm cho dataset.

## 17. Đối chiếu vị trí trong mã

| Nội dung | Vị trí |
|---|---|
| Vector và nhãn metadata | model.py, WEIGHTS, DOMAINS, METADATA_LABELS |
| Công thức Quality | model.py, quality_metrics |
| Cách chia trọng số nhãn và coverage | model.py, equal_label_weights, summarize |
| Lineage, Provenance, Documentation | model.py, automatic_evaluation |
| Năm chiều nhập điểm | model.py, manual_evaluation |
| Điểm dataset và blocker | model.py, evaluate |
| Thống kê bảng và quan hệ | profiling.py, _profile |
| Nguồn tham chiếu | sources.py, verify |
| Ngữ cảnh và biểu mẫu nhập điểm | static/app.js, ratingContext, formView |
| Lưu và so sánh | workflow.py, execute, compare |

Tài liệu này được đối chiếu bằng cách đọc mã. Chưa chạy bộ test hay benchmark để xác nhận hành vi trên từng định dạng dữ liệu.



