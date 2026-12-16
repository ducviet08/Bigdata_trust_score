# Domain profiles và cơ sở chọn trọng số

## 1. Mục tiêu và giới hạn

Workspace dùng **domain** để chọn bộ trọng số rules-based cho chín tiêu chí. Domain trả lời dữ liệu thuộc bối cảnh ngành nào; trường **Mục đích sử dụng** riêng trả lời nhóm định dùng dữ liệu để làm gì. Ví dụ dữ liệu y tế dùng cho nghiên cứu hồi cứu vẫn thuộc healthcare, nhưng yêu cầu freshness có thể khác vận hành lâm sàng.

> **Các tỷ lệ dưới đây là baseline thiết kế của dự án**, xây từ ưu tiên nghiệp vụ và tài liệu tham khảo; không nguồn nào quy định một ngành phải dùng đúng các phần trăm này. Đây không phải trọng số pháp lý, chứng nhận HIPAA/BCBS 239/GS1 hoặc kết quả hiệu chỉnh thực nghiệm. Nhóm cần review, ghi người/ngày duyệt và làm sensitivity analysis trước khi coi là chính thức.

## 2. Cơ chế chọn domain

Trong thẻ **Đánh giá**, người dùng bắt buộc chọn đúng một lựa chọn. Không có mặc định None và server từ chối request thiếu domain:

| Mã lưu | Nhãn giao diện | Cách chọn trọng số |
|---|---|---|
| `healthcare` | Y tế | Vector y tế dưới đây |
| `finance` | Tài chính / ngân hàng | Vector tài chính dưới đây |
| `public_data` | Dữ liệu công | Giữ vector hiện tại trong `model.py` |
| `research` | Nghiên cứu | Giữ vector hiện tại trong `model.py` |
| `commerce` | Thương mại / bán lẻ | Vector thương mại dưới đây |
| `iot` | IoT / cảm biến | Giữ vector hiện tại trong `model.py` |
| `other` | Khác (mô tả thêm) | Dùng baseline chung hiện tại; bắt buộc nhập mô tả |

Domain do người dùng xác nhận, không suy đoán từ tên file, tên cột hay dữ liệu cá nhân. Với `other`, mô tả trống bị từ chối; mô tả được lưu cùng evidence/report và đưa vào policy signature so sánh. Trường purpose vẫn độc lập, hiện là mô tả tự do.

Khi chọn domain, giao diện hiển thị vector chín tiêu chí và tỷ lệ phần tự động/người dùng trước khi chấm. Report lưu mã/nhãn domain, mô tả `other` (nếu có), vector thực dùng và model version. Hai kết quả khác domain hoặc khác mô tả `other` không được so như cùng một chính sách.

## 3. Vector baseline đề xuất

| Tiêu chí | Y tế `healthcare` | Tài chính/ngân hàng `finance` | Thương mại/bán lẻ `commerce` | Lý do ưu tiên |
|---|---:|---:|---:|---|
| `quality` — Chất lượng | 25% | 25% | 25% | Nền tảng cho phân tích/quyết định; thiếu, sai khóa hay sai miền giá trị làm sai phép nối và kết quả downstream. |
| `lineage` — Lineage | 10% | 15% | 10% | Finance tăng để truy dấu số liệu rủi ro qua hệ thống/báo cáo; hai ngành kia vẫn cần tìm nguồn và lần biến đổi. |
| `provenance` — Nguồn gốc | 10% | 10% | 10% | Cần nhận diện nguồn, snapshot, checksum; hash không tự xác minh danh tính nhà phát hành. |
| `freshness` — Độ mới | 10% | 15% | 15% | Banking cần số liệu theo cut-off/tần suất rủi ro; commerce cần giá, tồn kho, đơn hàng đủ mới. Y tế phụ thuộc purpose nên dùng mức cân bằng và cần sub-profile sau. |
| `security` — Bảo mật | 15% | 10% | 10% | Y tế tăng do dữ liệu có thể nhận diện sức khỏe; finance/commerce vẫn có thể chứa thông tin tài chính, thanh toán hoặc khách hàng. |
| `access` — Tuân thủ truy cập | 15% | 10% | 10% | Y tế cần đúng người, đúng phạm vi; các ngành khác vẫn cần quyền và giấy phép phù hợp. |
| `ownership` — Chủ sở hữu | 5% | 5% | 5% | Cần trách nhiệm và đầu mối liên hệ, nhưng khai báo owner không thay thế kiểm tra thực tế. |
| `documentation` — Tài liệu | 5% | 5% | 5% | Schema, đơn vị, định nghĩa và giới hạn giúp dùng đúng; trong baseline này ưu tiên thấp hơn correctness/timeliness/access. |
| `incidents` — Lịch sử sự cố | 5% | 5% | 10% | Commerce dành thêm tỷ trọng cho sự cố feed, fraud, thanh toán/fulfilment; hiện vẫn dựa trên rating người dùng, chưa phải dự báo đã kiểm chứng. |
| **Tổng** | **100%** | **100%** | **100%** | |

Vector các domain khác được giữ nguyên; `other` dùng baseline hiện tại:

| Tiêu chí | `public_data` | `research` | `iot` | `other` |
|---|---:|---:|---:|---:|
| quality | 25% | 30% | 30% | 30% |
| lineage | 10% | 15% | 10% | 10% |
| provenance | 20% | 20% | 5% | 10% |
| freshness | 15% | 5% | 25% | 10% |
| security | 5% | 5% | 5% | 10% |
| access | 5% | 5% | 5% | 10% |
| ownership | 10% | 5% | 5% | 5% |
| documentation | 5% | 10% | 5% | 5% |
| incidents | 5% | 5% | 10% | 10% |
| **Tổng** | **100%** | **100%** | **100%** | **100%** |

## 4. Rationale theo nghiệp vụ và nguồn

### Y tế — `healthcare`

Hồ sơ sức khỏe có thể chứa ePHI/PHI. HHS mô tả HIPAA Security Rule đặt mục tiêu bảo vệ confidentiality, integrity và availability của ePHI; các kiểm soát liên quan gồm access control, xác thực, audit và bảo vệ dữ liệu khi truyền. Vì thế baseline đặt `security` và `access` mỗi loại 15%. `quality` 25% phản ánh nguy cơ dữ liệu sai/thiếu làm sai phân tích và quyết định chăm sóc; `lineage` + `provenance` 20% hỗ trợ điều tra nguồn và snapshot. Freshness 10% là compromise: luồng clinical có thể cần freshness cao, nghiên cứu lịch sử có thể không. Workspace hiện chưa chọn profile theo use-case.

HHS guidance áp dụng cho thực thể thuộc phạm vi HIPAA tại Hoa Kỳ. Đây là nguồn tham khảo về mối quan tâm nghiệp vụ, **không chứng minh hệ thống tuân thủ HIPAA**: [HHS — Summary of the HIPAA Security Rule](https://www.hhs.gov/hipaa/for-professionals/security/laws-regulations/index.html).

### Tài chính/ngân hàng — `finance`

BCBS 239 đặt trọng tâm vào governance, kiến trúc dữ liệu, accuracy/integrity, completeness, timeliness và adaptability cho risk data aggregation/reporting. Vì vậy `quality` là 25%, `lineage` 15% để truy dấu phép tổng hợp, và `freshness` 15% để phản ánh cut-off cùng tần suất theo mức biến động/mức trọng yếu của rủi ro. `provenance`, `security`, `access` mỗi loại 10%; owner, documentation và incident log mỗi loại 5% trong baseline này. Phạm vi tham chiếu chủ yếu là dữ liệu rủi ro/báo cáo ngân hàng, không đại diện mọi sản phẩm tài chính.

Tham khảo [Basel Committee/BIS — BCBS 239 principles](https://www.bis.org/publications/201301-guidelines-principles-effective-risk-data-aggregation-and-risk-reporting.pdf) và [BIS — implementation challenges cập nhật](https://www.bis.org/publications/implementation-principles-effective-risk-data-aggregation-and-risk-reporting-bcbs-239-principles). Các tài liệu định hướng thuộc tính cần quản trị, **không quy định các tỷ lệ phần trăm ở trên**.

### Thương mại/bán lẻ — `commerce`

Với catalog sản phẩm, giá, tồn kho, đơn hàng và chuỗi cung ứng, `quality` 25% ưu tiên dữ liệu chính xác/đầy đủ và nhất quán giữa mô tả trao đổi điện tử với hàng hóa; `freshness` 15% phản ánh thay đổi nhanh của giá, tồn kho, trạng thái đơn. `lineage` và `provenance` mỗi loại 10% giúp truy ngược feed nhà cung cấp và biến đổi. `security` và `access` mỗi loại 10% vì dataset thương mại có thể chứa thông tin khách hàng/thanh toán. `incidents` 10% dành chỗ cho sự cố feed, fraud hoặc fulfilment, nhưng code hiện chưa tự tính từ incident register.

GS1 mô tả product data cần accurate, complete, consistent, standards-based và time-stamped; framework còn nhấn mạnh data governance và kiểm tra chất lượng. Tham khảo [GS1 — Data Quality Framework for Brand Owners](https://www.gs1.org/sites/default/files/docs/gs1_dataquality_bestpractice_framework_brandowners.pdf) và [GS1 — Global Data Model market stages](https://ref.gs1.org/guidelines/gdm-market-stages/). Đây là đề xuất cho commerce tổng quát. Với dataset chứa thông tin thanh toán/khách hàng nhạy cảm, cần security blocker hoặc sub-profile riêng; không để điểm trung bình che vi phạm nghiêm trọng.

## 5. Cách code hiện tổng hợp và các giới hạn

1. `model.validate` chỉ chấp nhận domain có trong danh sách; `other` bắt buộc có mô tả tối đa 1.000 ký tự.
2. `model.py` lấy vector 9 chiều; các vector đều phải cộng đúng 100%. `other` lấy vector chung cũ.
3. Trong phiên bản hiện tại, `quality`, `lineage`, `provenance`, `documentation` có kiểm tra tự động; năm chiều còn lại chủ yếu dùng điểm do người dùng nhập. Trọng số không biến một khai báo thủ công thành bằng chứng tự xác minh.
4. Report lưu domain, mô tả other, vector và model version. `workflow.compare` coi domain/mô tả khác nhau là chính sách không tương thích.
5. Score phải đọc cùng coverage/status; trọng số không thay thế điều kiện chặn rủi ro nghiêm trọng.

## 6. Việc cần nghiệm thu

- [ ] Nhóm và giảng viên duyệt domain, vector và rationale; ghi người/ngày/phiên bản.
- [ ] Làm sensitivity analysis ±5 điểm phần trăm, điều chỉnh các chiều khác để tổng vẫn là 100%.
- [ ] Kiểm tra thiếu domain, tất cả lựa chọn, `other` thiếu mô tả/có mô tả, report, history và compare.
- [ ] Xem xét sub-profile theo purpose: clinical operations so với research historical; catalog so với transaction/customer data.
- [ ] Không tuyên bố vector là chuẩn luật định hoặc chứng nhận nếu không có nguồn quy định đúng các tỷ lệ.
