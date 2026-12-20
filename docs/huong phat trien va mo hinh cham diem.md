# Hướng phát triển và mô hình chấm điểm

## 1. Quyết định thiết kế

Giữ Workspace Python và DuckDB làm đường chạy chính. Tách phép đo, bằng chứng, chính sách và phép tổng hợp. Giữ 9 tiêu chí để đáp ứng Subject 19, bổ sung quy tắc theo mục đích và phiên bản. Bắt đầu bằng Olist cho phân tích doanh thu lịch sử, sau đó kiểm tra một dataset ngoài Olist.

Phương án này ưu tiên khả năng kiểm chứng, chi phí triển khai và tính giải thích. Chưa có thực nghiệm chứng minh vector trọng số tối ưu toàn cục. So sánh thực nghiệm với các phương án khác sẽ quyết định có cần điều chỉnh hay không.

Nguồn và giới hạn áp dụng ở [References](../References/references.md). Công thức dưới đây là **chính sách thử nghiệm của dự án**, lấy cảm hứng từ nghiên cứu và cần kiểm định.

## 2. Hiện trạng và khoảng trống

| Thành phần | Hiện trạng đọc từ mã | Thay đổi đề xuất |
|---|---|---|
| Profiling | Có số dòng, null, trùng, kiểu gợi ý, khóa và FK; một số quy tắc theo tên Olist | Tách profile nghiệp vụ khỏi phép đo, xác nhận khóa và quan hệ trước khi tính điểm |
| Cấu hình bảng | Có required, key, check_refs, check_validity, weight trong form | Bảo đảm từng cấu hình đi vào phép kiểm tra và trọng số thực tế; kiểm thử độc lập |
| Scoring | Có 9 chiều, 4 nhóm tự động và 5 nhóm dùng rating thủ công | Chuyển rating thành bằng chứng có cấu trúc, giữ UNKNOWN khi chưa xác minh |
| Tổng hợp | Có hàm tổng hợp và coverage; điểm dataset chỉ xuất khi cả hai nhóm hoàn tất | Tính điểm tạm từ một tập trọng số hiệu dụng thống nhất, tránh chuẩn hóa hai lần |
| Lineage | Manifest và run có thể đủ để nhận điểm cao | Định nghĩa rõ phạm vi liên kết bắt buộc, tách truy vết nội bộ và nguồn bên ngoài |
| Provenance | URL và checksum đóng góp điểm | Phân biệt khai báo, định danh snapshot, đối chiếu và xác minh nguồn |
| Tài liệu | Có file hoặc tên/kiểu cột được tính điểm | Kiểm tra nội dung mô tả bắt buộc và phiên bản, tránh đồng nhất schema suy ra với tài liệu |
| Freshness và incident | Có trường khai báo và rating; chưa tính đầy đủ từ lịch và sổ sự cố | Tính từ thời điểm, lịch và bản ghi sự cố có xác nhận |
| So sánh | Có so sánh policy, score và coverage | Lưu lịch sử metric theo phạm vi, so phân phối và theo dõi thay đổi từng kiểm tra |
| ML | Chưa có scorer học từ nhãn sự cố | Thực nghiệm sau baseline, chỉ kết luận trong phạm vi nhãn và tập kiểm thử |

Đây là đối chiếu tĩnh từ model.py, profiling.py và workflow.py. Cần xác minh hành vi bằng test trước khi thay đổi. Tài liệu đặc tả cũ có công thức khác một số đường chạy hiện tại, vì vậy phải cập nhật đồng bộ khi triển khai.

## 3. Input và output

### Input

1. **Dataset version** gồm tệp gốc, bảng, schema quan sát, checksum, thời điểm nhận và định danh phiên bản.
2. **Purpose và domain** gồm mục đích, loại snapshot, bảng quan trọng, policy version, vector trọng số và quy tắc bắt buộc.
3. **Data contract** gồm cột bắt buộc, kiểu/miền kỳ vọng, khóa, quan hệ, quy tắc nghiệp vụ, lịch cập nhật và đơn vị thời gian. Gợi ý tự động cần xác nhận trước khi dùng.
4. **Evidence snapshot** gồm nguồn và phiên bản, các bước xử lý, tài liệu, xác nhận chủ sở hữu, kết quả đánh giá quản trị và sổ sự cố. Mỗi bằng chứng có phạm vi, thời điểm, nguồn, trạng thái xác minh và thời hạn nếu áp dụng.
5. **Evaluation context** gồm thời điểm chấm, model/rule version, engine, profile ID và run ID.

### Output

- Kết quả từng check gồm số đạt, số áp dụng, số đã quan sát, điểm hoặc null, trạng thái, nguồn, thời điểm, phạm vi và lý do.
- Điểm và coverage từng chiều, điểm tạm hoặc chính thức của dataset, vector trọng số và đóng góp.
- Trạng thái phù hợp mục đích, danh sách điều kiện bắt buộc vi phạm hoặc chưa xác minh.
- So sánh với baseline tương thích, thay đổi score, coverage, metric và lý do cảnh báo.
- Báo cáo có định danh dataset version, evaluation và policy để tính lại.

## 4. Pipeline

~~~mermaid
flowchart TD
    A[Tiếp nhận và lưu phiên bản] --> B[Profiling và metadata]
    B --> C[Xác nhận contract và bằng chứng]
    C --> D[Chạy kiểm tra bảng và liên bảng]
    C --> E[Đánh giá bằng chứng quản trị]
    D --> F[Chuẩn hóa kết quả metric]
    E --> F
    F --> G[Tổng hợp theo chiều và trọng số]
    G --> H[Điểm coverage và trạng thái sử dụng]
    H --> I[Lưu evaluation và báo cáo]
    I --> J[So sánh lịch sử tương thích]
~~~

Giữ dữ liệu gốc bất biến. Chuẩn hóa biểu diễn trên bản xử lý có ghi phiên bản. Mỗi lần chấm đóng băng bằng chứng và policy. Sửa dữ liệu tạo version mới, bổ sung bằng chứng tạo evaluation mới.

## 5. Quy tắc đo và trạng thái

Với phép kiểm tra tỷ lệ có mẫu số xác định, điểm trên thang 0–100 là

~~~text
s = 100 × passed / total
~~~

Mẫu số là số đơn vị thực sự áp dụng theo contract. Ví dụ completeness chỉ tính ô bắt buộc, FK chỉ tính khóa con không rỗng và báo riêng khóa thiếu. Dữ liệu rỗng hợp lệ theo nghiệp vụ không bị phạt.

| Trạng thái | Xử lý |
|---|---|
| PASS | Đã xác minh đạt điều kiện, lưu điểm đo và ngưỡng |
| FAIL | Đã xác minh vi phạm, vẫn có thể có điểm tỷ lệ lớn hơn 0 |
| UNKNOWN | Thiếu bằng chứng, lỗi thực thi hoặc hết hạn, điểm null và giữ trong mẫu số coverage |
| NOT_APPLICABLE | Có căn cứ không áp dụng theo policy, loại khỏi mẫu số |
 
Phân biệt trạng thái điều kiện với điểm tỷ lệ. Ví dụ 99/100 khóa đúng có thể cho 99 điểm và FAIL nếu quy tắc bắt buộc đạt 100%. Mẫu số 0 cần xác định lý do. Không có dữ liệu do thiếu đầu vào là UNKNOWN, trường hợp thực sự không có đối tượng áp dụng mới là NOT_APPLICABLE.

## 6. Công thức từng tiêu chí

### 6.1 Quality

Baseline thử nghiệm dùng năm nhóm, tổng trọng số bằng 1.

| Nhóm | Trọng số | Điểm |
|---|---:|---|
| Completeness | 0,30 | 100 × ô bắt buộc có giá trị / ô bắt buộc |
| Validity | 0,25 | 100 × giá trị đúng kiểu và miền / giá trị áp dụng |
| Uniqueness | 0,20 | 100 × dòng có khóa đầy đủ và xuất hiện đúng một lần / dòng cần khóa |
| Referential integrity | 0,15 | 100 × tham chiếu hợp lệ / tham chiếu cần kiểm tra |
| Business consistency | 0,10 | 100 × lượt kiểm tra nghiệp vụ đạt / lượt áp dụng |

Q = 0,30 C + 0,25 V + 0,20 U + 0,15 R + 0,10 B khi cả năm nhóm được đánh giá.

Ví dụ C=96, V=98, U=99, R=97, B=90 thì Q=96,65. Nếu B chưa đánh giá, điểm Quality tạm là 87,65 / 0,90 = 97,39 và coverage Quality là 90%. Không dùng 97,39 như điểm đã đủ bằng chứng.

Trong từng nhóm, định nghĩa trọng số check theo vai trò bảng và mục đích. Không đếm cùng một quan hệ FK hai lần ở bảng con và dataset. Khi tổng hợp nhiều bảng, chuẩn hóa trọng số bảng trong cùng nhóm áp dụng. Quy tắc liên bảng có ID riêng và được tính một lần theo trọng số đã khai báo.

Accuracy ngữ nghĩa chỉ đo khi có nguồn đối chiếu độc lập. Ghi phạm vi xác minh và cách lấy mẫu. Điểm validity không thay thế accuracy thực tế. Các quy tắc doanh thu cần xác nhận đơn vị, thời điểm, trạng thái đơn và cách xử lý phí/hoàn tiền trước khi so sánh tổng.

### 6.2 Lineage

Đề xuất kiểm tra mức đầy đủ của liên kết đầu vào/đầu ra và bước biến đổi bắt buộc. L = 100 × số liên kết có định danh và bằng chứng hợp lệ / số liên kết bắt buộc. Tách scope nội bộ Workspace và upstream. Không tự coi manifest của lần profiling là bằng chứng về lịch sử trước upload. Trọng số giữa các scope phải nằm trong policy.

### 6.3 Provenance

Chấm theo các kiểm tra có định nghĩa trước như nhận diện nguồn, định danh snapshot và đối chiếu với bản tham chiếu. URL khai báo là metadata, checksum tự tính chỉ nhận diện tệp. Chỉ ghi đối chiếu thành công khi so với tham chiếu xác định. Mục chưa có xác minh là UNKNOWN.

### 6.4 Freshness

Với dữ liệu định kỳ, F = 100 × số kỳ đến đúng hạn / số kỳ dự kiến trong cửa sổ đã chốt. Cần lịch, múi giờ, thời điểm đến và thời hạn cho mỗi kỳ. Nếu dùng tuổi dữ liệu, F = 100 × max(0, 1 − C/V)^s với C là tuổi, V là thời gian còn hữu ích dương, s là hệ số nhạy đã chọn. Không cộng cả hai cách cho cùng một tín hiệu nếu chưa định nghĩa trọng số. Snapshot lịch sử có thể không áp dụng lịch cập nhật, nhưng vẫn phải đánh giá phạm vi thời gian theo mục đích.

### 6.5 Security và access compliance

Hai chiều đánh giá mức đáp ứng yêu cầu quản trị đã xác định trong phạm vi dữ liệu. Dùng kết quả đánh giá có thẩm quyền và thời hạn, chấm theo tỷ lệ mục áp dụng đã xác minh đạt. Thiếu bằng chứng giữ UNKNOWN. Không suy diễn kết luận tuân thủ toàn diện từ một xác nhận đơn lẻ. Điều kiện bắt buộc có kết quả riêng.

### 6.6 Ownership và documentation

Ownership đo tỷ lệ yêu cầu về chủ sở hữu và xác nhận còn hiệu lực đã đạt. Documentation đo tỷ lệ mục tài liệu bắt buộc được đối chiếu với schema/version, gồm mục đích, nghĩa cột, đơn vị, khóa và giới hạn. Tồn tại file tài liệu chưa chứng minh nội dung đầy đủ.

### 6.7 Incident history

Baseline thử nghiệm dùng cửa sổ 90 ngày và mức phạt 5/15/30 cho sự cố nhẹ/vừa/nghiêm trọng, nhân 1,5 khi còn mở. I = max(0, 100 − tổng phạt). Chỉ tính sự cố thuộc phạm vi và đã biết tại thời điểm đánh giá, chống trùng ID. Nếu không xác nhận sổ sự cố bao phủ đủ cửa sổ thì UNKNOWN. Không có sự cố trong sổ đầy đủ có thể cho 100. Sự cố nghiêm trọng còn mở được báo riêng trong trạng thái sử dụng. Cửa sổ và mức phạt cần được thử nghiệm độ nhạy.

## 7. Tổng hợp điểm và coverage

Baseline chung hiện tại

| Chiều | Trọng số |
|---|---:|
| Quality | 30% |
| Lineage | 10% |
| Provenance | 10% |
| Freshness | 10% |
| Security | 10% |
| Access compliance | 10% |
| Ownership | 5% |
| Documentation | 5% |
| Incident history | 10% |

Các vector theo domain hiện có được giữ dưới dạng đề xuất, có version và lý do tại [domain profiles](domain%20profiles%20and%20weights.md). Tổng trọng số bằng 1. Không diễn giải các tỷ lệ như chuẩn bắt buộc của ngành.

### 7.1. Một quy tắc tổng hợp thống nhất

Gọi w_j là trọng số chiều, a_ji là trọng số check trong chiều j. Loại NOT_APPLICABLE theo policy, rồi chuẩn hóa các a còn lại về tổng 1 trong chiều. Nếu toàn bộ chiều không áp dụng, loại chiều và chuẩn hóa lại w cho các chiều còn áp dụng. UNKNOWN vẫn giữ trọng số. Trọng số hiệu dụng e_ji = w_j × a_ji sau chuẩn hóa.

Gọi A là tất cả check áp dụng, E là các check đã có điểm, gồm PASS và FAIL.

~~~text
coverage = 100 × sum(E, e) / sum(A, e)
score_partial = sum(E, e × score) / sum(E, e)
~~~

Khi E rỗng, score = null và coverage = 0 nếu A không rỗng. Khi A rỗng, cả score và coverage = null, trạng thái không áp dụng. Điểm từng chiều dùng cùng công thức trong phạm vi chiều. Điểm tổng lấy trực tiếp trọng số hiệu dụng của check, tránh nhân điểm chiều đã chuẩn hóa thiếu với trọng số đầy đủ.

Ví dụ bốn check có trọng số 0,4 / 0,3 / 0,2 / 0,1 và điểm 96 / 90 / UNKNOWN / 80.

~~~text
coverage = 100 × 0,8 / 1 = 80%
score_partial = (0,4×96 + 0,3×90 + 0,1×80) / 0,8 = 91,75
~~~

Hiển thị 91,75/100, coverage 80%, tạm tính. Nếu cần, khoảng điểm có thể có khi bổ sung phần chưa biết là 73,4 đến 93,4 theo giả định biên 0–100. Đây không phải khoảng tin cậy thống kê.

### 7.2. Ví dụ toàn dataset

Giả sử các chiều đã đo đầy đủ, trừ Provenance chưa đủ bằng chứng.

| Chiều | Trọng số | Điểm |
|---|---:|---:|
| Quality | 0,30 | 96,65 |
| Lineage | 0,10 | 90 |
| Provenance | 0,10 | UNKNOWN |
| Freshness | 0,10 | 100 |
| Security | 0,10 | 70 |
| Access compliance | 0,10 | 85 |
| Ownership | 0,05 | 100 |
| Documentation | 0,05 | 80 |
| Incident history | 0,10 | 60 |

Tổng đóng góp đã đo = 78,495. Coverage = 90%. Điểm tạm = 78,495 / 0,9 = 87,22. Số liệu minh họa, chưa phải kết quả Olist.

### 7.3. Quyết định sử dụng

Tách điểm tổng khỏi quyết định. Nếu quy tắc bắt buộc FAIL, trạng thái là chưa phù hợp mục đích. Nếu chưa có bằng chứng cho điều kiện bắt buộc, trạng thái chưa thể kết luận. Khi các điều kiện bắt buộc đạt, áp dụng ngưỡng điểm và coverage đã được phê duyệt cho mục đích. Mức 100% coverage có thể công bố đầy đủ, mức thấp hơn phải gắn tạm tính.

Ví dụ trùng order_id trong orders có thể làm phép nối doanh thu nhân đôi. Dù điểm tổng cao, quy tắc khóa bắt buộc vẫn quyết định trạng thái chưa phù hợp.

## 8. Theo dõi suy giảm

Lưu metric theo dataset, bảng, cột, rule version, purpose, domain, trọng số, phạm vi và thời điểm. Chỉ so sánh trực tiếp khi cùng chính sách và phạm vi tương thích. Đổi policy cần chấm lại cùng dữ liệu theo policy mới hoặc đánh dấu không tương thích.

Bước đầu so sánh run gần nhất và baseline được chọn. Ngưỡng thử nghiệm giảm 5 điểm và giảm coverage 10 điểm phần trăm được báo riêng. Khi coverage khác nhau, ưu tiên so trên tập check chung và báo phần thay đổi coverage. Sau đó thử ngưỡng từ lịch sử theo AVH, đánh giá trên cửa sổ thời gian giữ lại. Thay đổi phân phối có thể hợp lệ về nghiệp vụ, cần kiểm tra metric và bối cảnh trước khi kết luận suy giảm.

## 9. Vì sao chọn phương án này

- Tỷ lệ và trọng số cho phép truy lại đóng góp, tính tay và kiểm thử độc lập theo Pipino và Aljumaili.
- Contract theo mục đích tránh phạt dữ liệu lịch sử vì tuổi hoặc coi NULL hợp lệ là lỗi, phù hợp cách tiếp cận của Batini và Cai.
- Tách bằng chứng, coverage và điều kiện bắt buộc hạn chế việc điểm trung bình che khuất lỗi quan trọng.
- DuckDB tận dụng hệ thống hiện có. Cách khai báo và lưu metric theo Deequ giúp thay engine khi có nhu cầu và bằng chứng hiệu năng.
- Lịch sử metric theo hướng AVH tạo cảnh báo có thể giải thích. Mô hình học máy được so sánh trên nhãn sự cố độc lập và tập thời gian giữ lại.

Đây là lựa chọn thực dụng cho prototype. Kiểm chứng bằng sai số tính tay, tỷ lệ phát hiện lỗi, cảnh báo sai, độ nhạy trọng số, thời gian và bộ nhớ. Không khẳng định tối ưu trước khi có kết quả.

## 10. Thực nghiệm và giới hạn

Dùng Olist nguyên bản và các bản gieo lỗi có seed cho null, trùng khóa, FK và thay đổi phân phối. Giữ nhãn lỗi gieo riêng với sự cố thật. Đối chiếu cùng quy tắc và dữ liệu giữa các engine trước khi so hiệu năng. Nếu đủ nhãn thật, thử logistic regression và random forest dự báo sự cố trong một horizon xác định. So sánh trên cùng tập thời gian với rule-based, báo precision, recall, F1, PR-AUC và hiệu chuẩn. Điểm dự báo rủi ro là đầu ra riêng, chưa tự động thay điểm chất lượng hiện tại.

Theo dõi công việc trong [task list](task%20list.md).

## 11. Rubric chi tiết để triển khai

Các tỷ lệ nội bộ sau là đề xuất phiên bản đầu, cần duyệt cùng policy. Mỗi mục là một check có ID ổn định. Khi có nhiều mục con, tính tỷ lệ trên các mục con áp dụng đã xác minh và giữ mục chưa biết trong coverage. Không dùng một bằng chứng để cộng điểm hai lần cho cùng một câu hỏi.

| Chiều | Đầu vào và cách tính trong chiều |
|---|---|
| Quality | Năm nhóm ở mục 6.1. Trong từng nhóm, dùng trọng số bảng đã xác nhận, chuẩn hóa trên các bảng áp dụng. Quan hệ liên bảng gắn ID duy nhất và có trọng số riêng. Các quy tắc trong một bảng có trọng số khai báo, mặc định bằng nhau. |
| Lineage | 50% liên kết nguồn và đầu ra có định danh, 50% bước biến đổi bắt buộc có run và phiên bản truy vết được. Phạm vi upstream và nội bộ xác định trong policy; nếu cần cả hai thì chia trọng số scope trước khi đo. |
| Provenance | 30% định danh nguồn đã xác minh, 30% định danh snapshot nguồn, 40% đối chiếu nội dung với bản tham chiếu. Mỗi check 0 hoặc 100 khi có kết luận. Đối chiếu từng tệp theo trọng số bảng đã chốt. |
| Freshness | Chọn một cách đo tại mục 6.4 theo loại dữ liệu. Với snapshot lịch sử, lịch cập nhật không áp dụng có lý do; kiểm tra phạm vi lịch sử theo yêu cầu dùng. Thiếu lịch hoặc timestamp cần thiết là UNKNOWN. |
| Security | Tỷ lệ yêu cầu quản trị áp dụng đã được đánh giá có kết luận đạt, dùng kết quả xác nhận có thẩm quyền và còn hiệu lực. Chưa có kết quả giữ UNKNOWN. |
| Access compliance | Tỷ lệ yêu cầu sử dụng dữ liệu đã được xác minh phù hợp với chính sách được phê duyệt. Lưu phạm vi và người xác nhận; điều kiện bắt buộc có trạng thái riêng. |
| Ownership | 50% có chủ sở hữu được xác nhận, 30% có kênh liên hệ được xác nhận, 20% xác nhận còn hiệu lực. Chỉ khai tên chưa đủ để nhận điểm xác minh. |
| Documentation | 100 × số mục tài liệu bắt buộc đạt / số mục áp dụng. Mục gồm mục đích, mô tả cột, đơn vị khi cần, khóa và giới hạn. Mỗi mục có kết quả và liên kết tới phiên bản. |
| Incident history | Một check tính 100 trừ tổng phạt trong cửa sổ 90 ngày, chặn dưới tại 0. Mức nhẹ/vừa/nghiêm trọng 5/15/30, còn mở nhân 1,5. Chỉ tính bản ghi đã biết tại thời điểm chấm, theo ID duy nhất. Sổ chưa đủ phạm vi là UNKNOWN. |

Đối với check nhị phân, PASS = 100, FAIL = 0. Với check tỷ lệ, điểm vẫn tính theo tỷ lệ, PASS/FAIL xác định theo ngưỡng riêng. Mục chưa xác minh có score null. Nếu đánh giá một mẫu, ghi số đã kiểm tra, tổng đối tượng và cách lấy mẫu. Coverage của bằng chứng và coverage của mẫu dữ liệu là hai đại lượng khác nhau.

### Ví dụ từ input tới output

Một bảng orders có 1.000 dòng. Contract xác định 2 cột bắt buộc, tổng 2.000 ô. Có 80 ô thiếu, nên completeness = 96. Có 980/1.000 giá trị trạng thái hợp lệ, nên validity = 98. Có 990/1.000 dòng có khóa đầy đủ xuất hiện đúng một lần, nên uniqueness = 99. Có 970/1.000 tham chiếu hợp lệ, nên integrity = 97. Có 900/1.000 lượt kiểm tra nghiệp vụ đạt, nên business consistency = 90. Đây là số giả định để kiểm thử.

Quality = 0,30×96 + 0,25×98 + 0,20×99 + 0,15×97 + 0,10×90 = 96,65.

Kết quả check cần giữ tử số, mẫu số và scope. Nếu kiểm tra nghiệp vụ chưa chạy, score của nó là null. Quality tạm = 87,65 / 0,90 = 97,39 và coverage Quality = 90%. Nếu khóa đơn vi phạm ngưỡng bắt buộc 100%, trạng thái sử dụng vẫn chưa phù hợp.

### So sánh phương án tổng hợp

Trung bình trọng số phù hợp cho các chỉ số có khả năng bù trừ đã được phê duyệt. Dùng điều kiện bắt buộc cho lỗi không thể bù trừ. Hàm min nhạy với thành phần yếu nhất, có thể thử làm đối chứng cho một nhóm tiêu chí. Bayesian hoặc mô hình học máy cần giả định và dữ liệu nhãn phù hợp. Đánh giá các phương án trên cùng tập lỗi, đo khả năng phát hiện, cảnh báo sai, độ nhạy trọng số và khả năng giải thích trước khi thay baseline.


## 12. Quy ước tổng hợp nhiều bảng

Trong mỗi nhóm Quality, một bảng có trọng số do policy xác định. Trong bảng, các check có trọng số đã khai báo và mặc định bằng nhau. Chuẩn hóa trọng số theo từng cấp sau khi loại mục không áp dụng có lý do. Các check liên bảng có ID duy nhất, gắn với bảng con và được tính đúng một lần. UNKNOWN giữ phần trọng số của nó ở mọi cấp.

Ví dụ hai bảng có trọng số 3 và 1 trong nhóm completeness. Bảng A đạt 90, bảng B đạt 70, cả hai đủ bằng chứng. Điểm nhóm bằng 0,75 × 90 + 0,25 × 70 = 85. Nếu B chưa đánh giá, điểm tạm là 90, coverage nhóm là 75%. Không gán B bằng 0 hoặc 100.

Nếu một bảng có nhiều check, coverage của bảng là tỷ trọng check đã có điểm. Tích các trọng số cấp chiều, nhóm, bảng và check tạo trọng số hiệu dụng. Dùng các trọng số này trực tiếp để tính điểm và coverage toàn dataset.

## 13. Ví dụ hợp đồng đầu vào và kết quả

Đây là ví dụ thiết kế rút gọn cho một check, chưa phải định dạng API hiện tại.

~~~json
{
  "dataset_version": "olist-v2",
  "profile_run": "profile-002",
  "policy_version": "commerce-revenue-v1",
  "purpose": "historical_revenue",
  "check": {
    "id": "orders.order_id.unique",
    "dimension": "quality",
    "scope": "orders",
    "type": "unique_key",
    "columns": ["order_id"],
    "threshold": 1.0,
    "critical": true
  }
}
~~~

~~~json
{
  "check_id": "orders.order_id.unique",
  "scope": "orders",
  "passed": 990,
  "total": 1000,
  "score": 99,
  "status": "FAIL",
  "reason": "10 dòng thiếu khóa hoặc có khóa xuất hiện nhiều lần",
  "evidence_ref": "profile-002",
  "policy_version": "commerce-revenue-v1",
  "critical": true
}
~~~

Trong ví dụ, 990 là số dòng có khóa đầy đủ và xuất hiện đúng một lần. Cả nhóm khóa trùng đều bị tính là dòng không đạt. Ngưỡng 100% khiến check FAIL dù điểm tỷ lệ là 99. Kết quả dataset có trạng thái chưa phù hợp nếu check này bắt buộc. Mỗi report còn lưu trọng số hiệu dụng, thời điểm quan sát và kết quả các check khác.

Với nguồn lịch sử, có thể đo độ bao phủ thời gian bằng số kỳ yêu cầu có dữ liệu theo contract chia số kỳ yêu cầu. Cần quy định độ dài kỳ, phạm vi và điều kiện kỳ có dữ liệu trước khi tính. Sự xuất hiện của một kỳ không chứng minh dữ liệu trong kỳ đã đầy đủ.

## 14. Kiểm chứng lựa chọn

So sánh ba phương án trên cùng dữ liệu và cùng tập lỗi đã gán nhãn.

| Phương án | Lợi ích | Hạn chế cần đo |
|---|---|---|
| Trung bình trọng số | Dễ tính lại và giải thích đóng góp | Điểm cao có thể bù lỗi quan trọng |
| Trung bình trọng số kèm điều kiện bắt buộc | Giữ khả năng giải thích và thể hiện lỗi chặn | Cần xác định đúng điều kiện theo mục đích |
| Hàm min cho nhóm quan trọng | Nhạy với thành phần yếu nhất | Có thể quá bảo thủ khi một metric nhiễu |

Chọn phương án thứ hai làm baseline vì nhu cầu giải thích và điều kiện sử dụng của Subject 19. Đo precision, recall, tỷ lệ cảnh báo sai và thời gian xử lý trên lỗi gieo có kiểm soát. Với sự cố thực, đo riêng liên hệ với điểm trước sự cố. Thử thay đổi trọng số và ngưỡng để biết kết luận có ổn định không. Kết quả chưa được đo nên chưa thể kết luận phương án nào tốt nhất về thực nghiệm.
