# Sơ đồ luồng kiến trúc dự án Enterprise Data Trust Scoring

> Phạm vi as-built chỉ gồm `trust_workspace/`. Portal React/FastAPI/Streamlit/Spark trước đây đã được gỡ khỏi mã nguồn và không còn là luồng chạy của repo. Stack Docker cũ `bigdata_trust_score` trên máy phát triển đã dừng; container, PostgreSQL image/volume không bị xóa để giữ lịch sử. Stack `data-trust-workspace` mới đang chạy tách biệt. Project Google Cloud không bị thay đổi trong bước dọn luồng local này. Thư mục `data/` là dữ liệu người dùng nên được giữ lại, không thuộc phần mã cần gỡ. Tài liệu deployment GCP cần đối chiếu với Cloud Console; script triển khai chỉ mô tả cấu hình dự kiến.

## 1. Thành phần và kiến trúc

```mermaid
flowchart LR
    U[Người dùng] --> B[Trình duyệt<br/>static/index.html + app.js]
    B -->|JSON API| S[Cloud Run service / local web<br/>server.py · Tornado]
    B -->|Upload trực tiếp trên GCP| G[(Cloud Storage)]
    B -->|Upload qua API local| S
    S --> W[workflow.py<br/>validate · queue · state]
    W --> M[(Firestore trên GCP<br/>SQLite local)]
    W -->|gọi theo version/run| J[Cloud Run Job / local worker<br/>worker.py]
    J --> F[formats.py<br/>chuẩn hóa tệp]
    F --> P[profiling.py<br/>DuckDB / SQLite]
    P --> Q[sources.py<br/>đối chiếu nguồn]
    J --> R[model.py<br/>9 tiêu chí rules-based]
    J -->|đọc raw / ghi profile, report| G
    J -->|cập nhật state/history| M
    S -->|đọc trạng thái/kết quả| M
    S -->|đọc kết quả| G
    S --> B
```

### Vai trò các lớp

| Lớp | File/thành phần | Nhiệm vụ |
|---|---|---|
| Giao diện | `trust_workspace/static/index.html`, `app.js`, `style.css` | Nhận tên dataset, domain, file; upload; hiển thị trạng thái, metadata, biểu mẫu bằng chứng, điểm, lịch sử và JSON report. |
| API | `trust_workspace/server.py` | Phục vụ trang tĩnh và endpoint `/api/versions...`; xác thực IAP assertion trên GCP; giới hạn request và kiểm tra nguồn gọi ở local. API điều phối chứ không trực tiếp làm profiling nặng. |
| Điều phối/nghiệp vụ | `trust_workspace/workflow.py` | Kiểm tra manifest, tạo version, nhận upload session, đưa profile/score vào queue, ngăn chạy trùng, worker claim job, ghi result và cập nhật history. |
| Đọc dữ liệu | `formats.py`, `profiling.py`, `sources.py` | Đọc/chuẩn hóa CSV, TSV, Parquet vô hướng, Excel, JSON/JSONL (object lồng flatten, array giữ JSON text), ZIP; tính metadata/chất lượng; đối chiếu nguồn khi có thể. |
| Tính điểm | `trust_workspace/model.py` | Kiểm tra biểu mẫu, áp rule và trọng số theo domain, tổng hợp điểm/coverage/trạng thái, trả nguyên nhân và blockers. Đây là rules-based, chưa phải ML. |
| Lưu trữ | `trust_workspace/storage.py` | Local: SQLite và blob trên volume. GCP: Firestore cho metadata/state và Cloud Storage cho raw/profile/report. |
| Worker | `trust_workspace/worker.py` | Chạy độc lập với web để profiling/chấm điểm; local worker poll queue, Cloud Run Job xử lý version/run được yêu cầu. |

## 2. Luồng chính từ upload tới report

1. **Tạo version:** giao diện gửi title, manifest (tên và kích thước), lựa chọn sheet/JSON và nguồn tham chiếu. API gọi `workflow.create`; backend xác thực định dạng, tên, size và số lượng; tạo ID version ở trạng thái `uploading`. Domain được chọn ở bước đánh giá, chưa lưu ở metadata version.
2. **Upload raw:** local gửi qua API và ghi blob local. Trên GCP, API tạo upload session để trình duyệt gửi trực tiếp lên bucket. Tệp gắn với version và không được ghi đè.
3. **Bắt đầu profiling:** sau khi upload đủ, `workflow.queue` kiểm tra kích thước theo manifest, đặt trạng thái `queued` và request ID. Worker local nhận queue; GCP gọi Cloud Run Job.
4. **Chuẩn hóa và profiling:** `workflow.execute` worker tải raw vào thư mục tạm, chuẩn hóa format, rồi profiler đếm dòng/cột/null/unique/duplicate, gợi ý kiểu, khóa/quan hệ và một số validity. Gợi ý quan hệ/khóa cần người dùng xác nhận trước khi dùng.
5. **Đối chiếu nguồn:** `sources.py` kiểm tra nguồn tham chiếu trong giới hạn cấu hình, có thể so SHA-256 hoặc nội dung theo khóa. URL được nhập không tự chứng minh nhà phát hành đáng tin.
6. **Lưu profile:** worker ghi profile JSON bất biến vào storage và cập nhật version/history trong metadata. UI đọc lại trạng thái `ready` và hiển thị metadata.
7. **Nhập bằng chứng:** người dùng chọn domain bắt buộc, mục đích, required columns, khóa, validity/FK, freshness và evidence quản trị. Nếu chọn `other`, người dùng phải nhập mô tả. `model.validate` kiểm tra form trước khi queue chấm.
8. **Rules-based scoring:** worker gọi `model.evaluate`, lấy vector 9 tiêu chí theo domain đã chọn trong form, tính từng dimension/bảng/dataset, coverage, blockers và so sánh lịch sử tương thích.
9. **Xem kết quả:** report JSON gồm model/policy version, domain, vector trọng số, điểm, coverage, bằng chứng/rule details, trạng thái và blocker. UI có thể xem lịch sử/tải JSON.

### Đường local và GCP khác nhau

| Hành vi | Local | GCP |
|---|---|---|
| Web | Docker Compose service, `server.py` ở cổng 8080 | Cloud Run service `trust-workspace`, qua IAP theo cấu hình deploy |
| Worker | Container `worker.py` poll queue chung | Cloud Run Job được web gọi |
| Metadata | SQLite trong volume | Firestore |
| File raw/profile/report | Blob trong volume | Cloud Storage; browser upload trực tiếp theo session |
| Profiling engine | DuckDB mặc định trong Docker; SQLite có thể dùng local/test | DuckDB theo image/configuration dự kiến |

## 3. Hồ sơ domain và chính sách scoring

- Domain được chọn bắt buộc trong **Đánh giá**: `healthcare`, `finance`, `public_data`, `research`, `commerce`, `iot`, `other`. `other` dùng vector chung hiện có và yêu cầu mô tả tự do. Server từ chối domain rỗng/không hợp lệ và `other` không có mô tả.
- Y tế, tài chính/ngân hàng và thương mại/bán lẻ có vector đề xuất riêng; `public_data`, `research`, `iot` giữ vector trước thay đổi; `other` dùng baseline `WEIGHTS`. Chi tiết chín chiều, rationale và nguồn nghiệp vụ ở [domain profiles and weights](domain%20profiles%20and%20weights.md). Các tỷ lệ là giả thuyết prototype, không phải con số được chuẩn/ngành quy định; cần nhóm/giảng viên duyệt.
- Domain hiện được lưu cùng evaluation evidence/report, chưa được lưu trong dataset version/profile. Trường purpose vẫn nhập tự do và không tự suy domain.
- Bốn tiêu chí có rule tự động hiện tại là quality, lineage, provenance, documentation; năm tiêu chí còn lại chủ yếu dùng rating nhập vào. Một score không đồng nghĩa mọi tiêu chí đã được xác minh tự động.
- Compare chỉ đánh dấu tương thích nếu model/policy, domain, mô tả `other`, purpose, freshness và cấu hình bảng tương ứng giống nhau.

## 4. Chín tiêu chí và giới hạn đo lường hiện tại

| Tiêu chí | Bằng chứng hiện có | Khoảng trống cần nhớ |
|---|---|---|
| Chất lượng | Profiling null/unique/key, validity/FK một số bộ dữ liệu; người dùng xác nhận required/key/rules | Cần golden data, trường hợp bảng rỗng/khóa kép/null và kiểm chứng count độc lập. |
| Lineage | Manifest/version/profile/run nội bộ; upstream có attestation | Lineage trước khi nạp chưa được tự động xác minh. |
| Nguồn gốc | URL/metadata tùy khả năng, snapshot, checksum hoặc so theo khóa | Checksum không chứng minh danh tính nhà phát hành. |
| Độ mới | Người dùng rating theo ngữ cảnh ngày nguồn/khoảng thời gian quan sát | Chưa tính độ trễ so với SLA từ timestamp; static chưa có N/A có lý do ở model score. |
| Bảo mật | Attestation; một số cấu hình bucket quan sát được trên GCP | Không phải audit đầy đủ toàn project. |
| Tuân thủ truy cập | Attestation và có thể kiểm tra public binding trực tiếp của bucket | Chưa đánh giá đầy đủ quyền kế thừa/role-resource-action. |
| Sở hữu | Owner/contact/attestation | Chưa xác minh owner từ registry độc lập. |
| Tài liệu | Attestation và schema profiler thấy được | Chưa đo checklist tài liệu khớp schema đầy đủ. |
| Sự cố | Người dùng rating theo nhãn metadata; tên bảng incident chỉ là ngữ cảnh gợi ý | Counts/severity/open hiện chưa tham gia công thức; chưa có incident register/window 90 ngày được xác minh. |

### Cách hiểu score và coverage

Mỗi rule có score 0–100 và trọng số. Trong từng dimension, score là trung bình theo trọng số của các rule đã đo; coverage là tỷ lệ trọng số có evidence trên phần được áp dụng. Score dataset tổng hợp qua 9 dimension theo vector domain, loại phần chưa đo/N/A khỏi mẫu số theo logic hiện tại. Domain bắt buộc chọn trước khi chấm; `provisional` nghĩa chưa đủ evidence/rating áp dụng, `blocked` nghĩa có blocker; không gọi điểm cao với coverage thấp là tin cậy toàn diện.

Chất lượng có trọng số con: completeness 30%, validity 25%, uniqueness 20%, referential integrity 25%. Các quy tắc quản trị như owner, freshness, incident phần lớn dựa vào thông tin người dùng khai báo; hiện chưa phải tất cả đều tự động xác minh.

## 5. Tài nguyên GCP đã quan sát

Tại lần xem Cloud Console ngày 16/12/2026, project là `bigdata-project-group08`, Cloud Run service `trust-workspace` ở `asia-southeast1` healthy và URL `https://trust-workspace-189984741607.asia-southeast1.run.app`. Cloud Run Job `trust-workspace-worker` được trang Overview đánh dấu có lỗi lúc quan sát; log execution do nhóm gửi ngày 03/12/2026 là lỗi ZIP của dữ liệu thử cũ và không được coi là blocker hiện tại theo xác nhận của nhóm. Chi tiết image/revision, cấu hình Job, bucket, Firestore và IAM cần kiểm tra lại trước lần deploy tiếp theo. Xem [hướng dẫn kiểm kê GCP](Lấy%20cấu%20hình%20triển%20khai%20Google%20Cloud.md).

## 6. Tệp bắt đầu làm quen

- Bắt đầu local: [README gốc](../README.md) và [README Workspace](../trust_workspace/README.md).
- Điểm/model: `trust_workspace/model.py`.
- API: `trust_workspace/server.py`.
- Luồng upload/job: `trust_workspace/workflow.py`.
- Worker: `trust_workspace/worker.py`.
- Định dạng/profiling: `trust_workspace/formats.py`, `trust_workspace/profiling.py`.
- Lưu trữ: `trust_workspace/storage.py`.
- Các task và bằng chứng cần hoàn thiện: [task list](task%20list.md).

## 7. Definition of Done cho luồng chính

- Tạo version, upload và profiling chạy thành công trên local và GCP.
- Chạy scoring với mọi domain, report lưu đúng policy/vector/mô tả `other`, kiểm tra tính tay khớp.
- 9 dimension đều có điểm hoặc trạng thái chưa đo/N/A cùng lý do; score luôn đi kèm coverage/status.
- Lịch sử không bị ghi đè; compare chéo domain/policy không phát cảnh báo sai.
- Có run ID, log và report có thể truy xuất; dữ liệu demo được phép sử dụng.
- README/runbook hướng dẫn một thành viên mới làm lại được luồng mà không chạy nhầm ứng dụng.
