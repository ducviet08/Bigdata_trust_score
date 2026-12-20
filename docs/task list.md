# Task list hoàn thiện Enterprise Data Trust Scoring

## 1. Hướng thống nhất

Workspace Python và DuckDB là ứng dụng chính. Ưu tiên sửa tính đúng của điểm, bằng chứng và quy tắc nghiệp vụ trước khi mở rộng thuật toán. Đọc [mô hình và pipeline](huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md) và [nguồn nghiên cứu](../References/references.md) trước khi thực hiện.

- [ ] Chưa thực hiện hoặc chưa có bằng chứng nghiệm thu.
- [~] Có nền tảng, còn việc phải xác minh.
- [x] Đã nghiệm thu với kết quả và phiên bản được ghi lại.

P0 là công việc ảnh hưởng tính đúng hoặc luồng chính. P1 là đánh giá và hoàn thiện đầu ra môn học. P2 là mở rộng có điều kiện. Các trạng thái hiện tại dựa trên đọc mã, cần log thử nghiệm để nghiệm thu.

## 2. Khoảng trống cần xử lý

| Hiện trạng | Việc thay đổi |
|---|---|
| Có 9 chiều và vector domain, nhiều điểm vẫn là rating | Giữ baseline, tính từ bằng chứng có cấu trúc và có hạn |
| Điểm tổng chỉ xuất khi đầy đủ hai nhóm | Tính điểm tạm theo trọng số hiệu dụng và hiển thị coverage |
| Manifest, URL, schema có thể được tính như bằng chứng đầy đủ | Tách định danh, xác minh nguồn, truy vết upstream và nội dung tài liệu |
| Form có cấu hình bảng nhưng phép tính chưa dùng đầy đủ | Áp dụng required, key, check_refs, check_validity và trọng số bảng sau xác nhận |
| Một số quy tắc gắn với tên Olist | Đưa vào profile nghiệp vụ có phiên bản, kiểm thử dataset khác |
| Freshness và incident chưa tính từ các trường số đếm hiện có | Tính từ lịch và sổ sự cố đủ phạm vi, giữ UNKNOWN nếu thiếu |
| So sánh chủ yếu score và coverage | Lưu metric, scope và policy; phát hiện thay đổi từng metric |
| Chưa có mô hình học và tập nhãn kiểm chứng | Thiết kế thực nghiệm theo thời gian, báo giới hạn khi thiếu nhãn |

## 3. Thực hiện tuần tự

### T0 — Chốt contract và công thức · P0

- [ ] Chốt mục đích Olist doanh thu lịch sử, định nghĩa bảng, khóa, quan hệ, phạm vi thời gian và điều kiện bắt buộc.
- [ ] Chốt 9 chiều, vector domain, trọng số nhóm Quality và các check tại tài liệu thiết kế. Ghi phiên bản, lý do và người duyệt.
- [ ] Định nghĩa kết quả check gồm ID, scope, passed/total, score, trạng thái, nguồn, thời điểm, trọng số và lý do.
- [ ] Chốt PASS, FAIL, UNKNOWN, NOT_APPLICABLE; quy tắc hết hạn và lỗi thực thi chuyển UNKNOWN. Phân biệt coverage bằng chứng và coverage mẫu.
- [ ] Viết ví dụ JSON và bảng tính tay cho đầy đủ, thiếu, không áp dụng và lỗi bắt buộc.

**Nghiệm thu** Có contract và rubric được nhóm duyệt, tổng trọng số đúng và ví dụ tính độc lập. T1 và T2 dùng cùng phiên bản contract.

### T1 — Sửa profiling và kiểm tra dữ liệu · P0

- [ ] Tạo golden dataset nhỏ có expected counts độc lập cho null, kiểu, miền, khóa đơn/ghép, FK và quy tắc nghiệp vụ.
- [ ] Áp dụng cấu hình bảng đã xác nhận vào phép đo; tách gợi ý khỏi quy tắc có hiệu lực.
- [ ] Đưa quy tắc Olist vào profile có version. Kiểm tra dataset ngoài Olist với cấu hình tường minh.
- [ ] Phân biệt thiếu parent, không có tham chiếu áp dụng và tham chiếu vi phạm. Tính mỗi quan hệ một lần.
- [ ] Áp dụng năm nhóm Quality và trọng số bảng theo contract. Ghi số đạt/tổng theo từng check.

**Nghiệm thu** DuckDB khớp expected counts; kiểm thử bảng rỗng, khóa thiếu/trùng và FK mồ côi. Có báo cáo không tính trùng.

### T2 — Tổng hợp điểm và trạng thái · P0

- [ ] Triển khai công thức trọng số hiệu dụng, coverage và điểm tạm tại mục 7 của thiết kế.
- [ ] Giữ UNKNOWN trong mẫu số coverage; loại NOT_APPLICABLE có lý do. Xử lý trường hợp không có check áp dụng.
- [ ] Lưu đóng góp từng check và từng chiều, policy/model version, evidence snapshot, engine và run ID.
- [ ] Áp dụng điều kiện bắt buộc theo mục đích. Lỗi đã xác nhận ưu tiên hơn thiếu bằng chứng.
- [ ] Viết test tính tay, test trọng số sai, test giảm coverage và test tính lại cùng đầu vào.

**Nghiệm thu** Ví dụ 91,75 với coverage 80% và ví dụ Quality 96,65 khớp sai số làm tròn đã chốt. Báo cáo có thể tính lại từ check results.

### T3 — Hoàn thiện bằng chứng chín chiều · P0

- [ ] Tách lineage nội bộ và upstream, lưu liên kết đầu vào, bước xử lý và đầu ra theo phiên bản.
- [ ] Tách khai báo nguồn, định danh snapshot và kết quả đối chiếu nội dung.
- [ ] Tính freshness theo lịch hoặc tuổi hữu ích, ghi rõ cách xử lý snapshot lịch sử.
- [ ] Chuyển các chiều quản trị sang kết quả xác nhận có phạm vi, người xác nhận và thời hạn.
- [ ] Đánh giá ownership và documentation theo rubric đã duyệt, đối chiếu phiên bản.
- [ ] Tạo sổ sự cố theo ID, thời điểm xảy ra/biết, mức độ và trạng thái. Tính phạt trong cửa sổ 90 ngày khi sổ đủ phạm vi.
- [ ] Kiểm thử bằng chứng hết hạn, thiếu, mâu thuẫn và sự cố trùng ID.

**Nghiệm thu** Chín chiều có lý do và bằng chứng; không coi khai báo chưa xác minh là kết quả đạt.

### T4 — Giao diện và luồng hoàn chỉnh · P0

- [ ] Hiển thị score tạm, coverage, trạng thái sử dụng và đóng góp theo chiều.
- [ ] Cho phép xác nhận quy tắc, bổ sung bằng chứng và chấm lại cùng phiên bản.
- [ ] Hiển thị lịch sử và report có policy, scope, lý do và thời điểm.
- [ ] Chạy upload → profile → xác nhận → score → report trên dữ liệu mẫu; lưu run ID và kết quả.

**Nghiệm thu** UI, API và kết quả tính tay nhất quán. Chấm lại không ghi đè lịch sử.

### T5 — Phát hiện suy giảm · P1

- [ ] Lưu chuỗi metric theo dataset, bảng/cột, rule và policy version.
- [ ] So sánh run tương thích; báo riêng thay đổi coverage, score và metric chung.
- [ ] Dùng ngưỡng thử nghiệm giảm 5 điểm và coverage 10 điểm phần trăm; ghi đây là tham số cần hiệu chỉnh.
- [ ] Thử thống kê phân phối theo kiểu dữ liệu và baseline từ lịch sử theo AVH khi đủ số lần chạy.
- [ ] Kiểm thử thay đổi hợp lệ, đổi policy, thiếu baseline và lỗi gieo có seed.

**Nghiệm thu** Cảnh báo có metric, baseline, run ID và lý do. Có số liệu phát hiện và cảnh báo sai trên tập kiểm thử.

### T6 — Đánh giá nghiên cứu và quy mô · P1

- [ ] Thu thập nhãn sự cố độc lập có quyền sử dụng, ghi thời điểm biết nhãn và cửa sổ dự đoán.
- [ ] Đánh giá liên hệ điểm trước sự cố với nhãn; báo cỡ mẫu, lệch lớp và giới hạn.
- [ ] Tách kết quả lỗi gieo khỏi sự cố thực. Thử logistic regression và random forest khi đủ nhãn; chia tập theo thời gian.
- [ ] So rule-based và learning-based trên cùng mục tiêu dự báo, cùng tập kiểm thử; báo precision, recall, F1, PR-AUC và hiệu chuẩn khi phù hợp.
- [ ] Chạy nhiều quy mô, ghi số dòng, dung lượng, thời gian, bộ nhớ và cấu hình máy. Nếu thử Spark, đối chiếu kết quả với DuckDB trước so hiệu năng.
- [ ] Thử độ nhạy trọng số và ngưỡng, ghi thay đổi thứ hạng và trạng thái sử dụng.

**Nghiệm thu** Có script và kết quả tái lập. Khi thiếu nhãn thật, ghi rõ khoảng trống và trao đổi với giảng viên về phạm vi thay thế. ML là thực nghiệm có điều kiện, yêu cầu so sánh của Subject 19 vẫn cần được xử lý.

### T7 — Nghiệm thu và bàn giao · P1

- [ ] Xác minh luồng trên deployment GCP của nhóm và lưu định danh phiên bản, run và report.
- [ ] Đồng bộ đặc tả, README, sơ đồ và bảng truy vết yêu cầu Subject 19 đến mã, test và kết quả.
- [ ] Hoàn thiện báo cáo LaTeX tiếng Việt IEEE hai cột từ 20 trang theo yêu cầu môn học, kiểm tra bản build.
- [ ] Hoàn thiện slide khoảng 30 phút, demo và phương án dự phòng.
- [ ] Ghi ngày nghiệm thu, commit, dataset version, policy version và người kiểm tra.

**Nghiệm thu** Mọi kết luận trong báo cáo có bằng chứng tương ứng, giới hạn được trình bày rõ.

## 4. Phụ thuộc và phân công

T0 → T1 và T2 → T3 → T4 → T5 → T6 → T7. Có thể chuẩn bị golden data và tài liệu song song với T0. T1 và T2 chỉ tích hợp khi cùng contract.

| Vai trò | Phụ trách |
|---|---|
| Người 1 | Rubric, tổng hợp điểm, coverage và test công thức |
| Người 2 | Profiling, quy tắc bảng, quan hệ và lineage |
| Người 3 | Bằng chứng quản trị, provenance, freshness và sổ sự cố |
| Người 4 | UI, tích hợp, đánh giá thực nghiệm và tài liệu bàn giao |

Mỗi kết quả cần một người kiểm tra chéo. Các mục vận hành và đầu ra môn học còn lại được giữ ở phần dưới.


## 5. Workstream C — Độ bền hệ thống, GCP, bảo mật và vận hành (P0/P1)

**Mục tiêu:** chứng minh prototype chạy ổn định trên deployment GCP hiện tại, an toàn với dataset được phép và có thể phục hồi/quan sát.

### C1. Xác nhận kiến trúc/deployment đang chạy

- [ ] Đối chiếu Cloud Run service, Cloud Run Job, revision/image digest, project/region, environment names (không ghi secret), Firestore database, bucket và IAP audience.
- [ ] Đối chiếu service account web/worker và IAM bindings theo least privilege; kiểm tra bucket uniform access/public access prevention/CORS.
- [ ] Thử member authorized được vào và principal không được cấp quyền bị chặn.
- [ ] Chạy một bộ CSV nhỏ không nhạy cảm: upload → profile → score → đọc history/report; lấy Cloud Logging theo version/run ID.
- [ ] Ghi rollback procedure (revision trước), resource owner và cost guardrail; không chạy lại `deploy.sh` trước khi biết script tác động resource nào.
- **Nghiệm thu:** biên bản GCP với ngày, image digest/revision, test principal (ẩn danh hóa), log links/IDs, report artifact và rollback hướng dẫn.

### C2. Độ bền workflow, upload và dữ liệu

- [ ] Kiểm thử manifest/file thiếu, size mismatch, ZIP traversal, malformed CSV/JSON, upload dở và retry.
- [ ] Kiểm thử idempotency request ID, simultaneous submissions, lease expiry, stale profile, worker timeout/crash và rerun.
- [ ] Kiểm tra commit chỉ công bố result sau khi blob đã lưu; không để state `ready` trỏ tới result thiếu.
- [ ] Kiểm tra lifecycle/retention raw, profile, report; deletion/privacy process; backup/restore Firestore và GCS phù hợp prototype.
- [ ] Kiểm tra giới hạn CPU/RAM/temp disk và task timeout trên data mục tiêu; quy trình khi vượt ngưỡng phải rõ.
- **Nghiệm thu:** failure scenario có trạng thái/error/recovery đúng; dữ liệu immutable/history cũ không bị ghi đè; benchmark ghi hàng/MB, thời gian, max memory và engine.

### C3. Observability, lỗi và hỗ trợ người dùng

- [ ] Mỗi log/job gắn correlation ID = version/run ID; không log raw row, token, secret hoặc PII.
- [ ] UI diễn đạt lỗi thành hành động sửa được; logs có chi tiết nội bộ nhưng không trả stack trace cho người dùng.
- [ ] Tạo dashboard/queries tối thiểu cho job success/fail/duration, upload failures, memory/timeouts; cảnh báo vận hành nếu phù hợp scope.
- [ ] Viết runbook: xem log, tìm job, retry, phân biệt lỗi format/quyền/quota/timeout, xử lý report mất liên kết.
- **Nghiệm thu:** diễn tập một lỗi upload và một lỗi worker; người trực có thể tìm đúng log và phục hồi theo runbook.

### C4. Bảo mật/riêng tư dữ liệu

- [ ] Phân loại dữ liệu demo (đặc biệt PII như tên, ngày sinh, địa chỉ, số giấy tờ trong `data_100k`).
- [ ] Chọn dữ liệu synthetic/ẩn danh hoặc ghi nhận phê duyệt rõ ràng trước khi upload lên GCP.
- [ ] Xác minh quyền truy cập thành viên; hiện README mô tả cùng workspace dùng chung cho thành viên IAP, không phải row-level authorization.
- [ ] Xác minh upload object private, access logs, retention, deletion và khả năng không lộ raw trong report/log.
- [ ] Ghi data handling statement trong README/báo cáo.
- **Nghiệm thu:** checklist được chủ dữ liệu/nhóm chấp thuận; phép thử unauthorized deny; không còn PII không được phép trong test artifact.

## 6. Workstream D — Sản phẩm dùng được và deliverables môn học (P1)

### D1. Hoàn thiện trải nghiệm kết quả và giải thích

- [ ] Hướng dẫn từng bước: chọn/upload, đọc metadata, xác nhận key/rules, nhập evidence, chạy score.
- [ ] Với mỗi dimension hiện score/coverage/status, rule contributions, count/numerator/denominator, evidence source/scope/observed time/expiry/reason.
- [ ] Có badge phân biệt automated, externally verified, manual attestation, unavailable và stale.
- [ ] Làm rõ provisional/blocked/assessed, N/A và suitability theo use case; điểm cao coverage thấp không hiện như recommendation phù hợp.
- [ ] History hiển thị version/run, policy/model version, score/coverage deltas và cảnh báo; không so các lần không comparable.
- [ ] Xuất report JSON và định dạng thân thiện (CSV/HTML/PDF nếu chốt); report tự chứa context cần thiết và không rò raw data.
- **Nghiệm thu:** user thử nghiệm làm được luồng không cần giải thích miệng; report tải về khớp UI/API; tất cả 9 tiêu chí có trạng thái/lý do.

### D2. Đặc tả hệ thống và kiến trúc

- [ ] Cập nhật `dac-ta-data-trust-scoring.md` từ “thiết kế đề xuất” thành as-built + planned sections.
- [ ] Nêu vấn đề, user/use cases, functional/non-functional requirements, architecture, sequence/data flow, interfaces, storage, formulas, evidence, deployment GCP, threat/privacy, evaluation plan.
- [ ] Bảng traceability: yêu cầu Subject 19 → tính năng → file/module → test/evidence → vị trí report.
- [ ] Mô tả Workspace hiện tại và phần chưa triển khai; ghi version/date/commit.
- **Nghiệm thu:** peer review; mọi sơ đồ và claim khớp deployment/commit; không lấy code/spec đề xuất làm bằng chứng feature shipped.

### D3. README vận hành

- [x] README gốc là cửa vào và hướng dẫn chạy Workspace duy nhất.
- [ ] Hướng dẫn build, cấu hình local, deployment GCP hiện tại (project/region theo môi trường nhóm, không secret), IAP access, upload, scoring, exports, logs, retry/rollback.
- [x] Ghi luồng format, giới hạn, flatten JSON nested, cách dùng array, cảnh báo PII và kết quả schema `data_100k` trong [luồng xử lý dữ liệu đầu vào](luồng%20xử%20lý%20dữ%20liệu%20đầu%20vào.md); cần xác nhận tải lớn end-to-end trên GCP.
- [ ] Nêu công thức/coverage và từng giới hạn chín tiêu chí, ML/incident validation status.
- [ ] README chỉ trích số liệu thực nghiệm có artifact/reproduction command/commit đi kèm; bỏ hoặc đánh dấu số liệu thuộc app cũ.
- **Nghiệm thu:** thành viên khác làm fresh-start theo docs; đối chiếu các lệnh với image và deployment thật; không có stale/conflicting instruction.

### D4. Báo cáo LaTeX tiếng Việt IEEE >=20 trang

- [ ] Tạo source `.tex`, bibliography, assets và hướng dẫn build; dùng IEEE two-column template phù hợp yêu cầu lớp.
- [ ] Nội dung: tóm tắt, problem, related work (có nguồn), requirements, architecture, data, formulas, implementation, GCP deployment, experiments, results, discussion/limits, conclusion, references.
- [ ] Chèn sơ đồ architecture/flow, bảng chín tiêu chí, scoring example, scenario table, performance table và comparative evaluation.
- [ ] Kiểm tra toàn bộ số liệu truy ngược được tới report/run/evaluation artifact; phân biệt real incidents và injected faults.
- [ ] Build PDF, kiểm tra số trang tối thiểu 20, template/figure/table readability, citations và lỗi compile.
- **Nghiệm thu:** `.tex` và PDF source-controlled; build sạch; >=20 trang hai cột; advisor/peer review; số liệu trùng artifact.

### D5. Slide ~30 phút và demo

- [ ] Lập kịch bản theo thời lượng: problem/motivation, 9 dimensions, architecture, demo, experimental design/results, limits/future work.
- [ ] Chuẩn bị live demo trên deployment đã kiểm chứng với dataset không nhạy cảm.
- [ ] Chuẩn bị fallback ảnh/video/report và IDs; không để demo phụ thuộc internet nếu có thể.
- [ ] Tập thuyết trình, phân vai nói và dự phòng Q&A về công thức, Big Data engine, GCP, incident/ML limitations.
- **Nghiệm thu:** `.pptx` hoàn chỉnh; rehearsal xấp xỉ 30 phút; dữ liệu demo đã duyệt; cả live path và fallback hoạt động.



## 7. Ma trận nghiệm thu mô hình

| Kết quả | Bằng chứng cần lưu |
|---|---|
| Metric đúng | Golden data, tử số/mẫu số và kết quả đối chiếu độc lập |
| Tổng hợp đúng | Bảng tính tay, JSON check results, score, coverage, đóng góp |
| Phù hợp mục đích | Trường hợp điểm cao nhưng quy tắc bắt buộc lỗi và trường hợp thiếu bằng chứng |
| Truy vết | Dataset version, run, policy và liên kết bằng chứng |
| Phát hiện suy giảm | Run tương thích và không tương thích, lý do cảnh báo, metric trước/sau |
| So sánh ML | Định nghĩa nhãn, thời gian chia tập, kết quả cùng tập kiểm thử và giới hạn |
| Quy mô | Dữ liệu, cấu hình máy, thời gian, bộ nhớ và kết quả kiểm tra tương đương |
| Bàn giao | Báo cáo, slide, README và phiên bản chạy được |

## 8. Điều kiện hoàn thành

- [ ] T0–T4 được nghiệm thu bằng test và report có thể tính lại.
- [ ] T5 có thử nghiệm cảnh báo với baseline tương thích và ghi rõ thay đổi coverage.
- [ ] T6 có kết quả thực nghiệm tái lập và nêu giới hạn nhãn thực.
- [ ] Công việc vận hành và đầu ra môn học ở phần 5–6 đã có bằng chứng.
- [ ] T7 hoàn tất, báo cáo khớp phiên bản sản phẩm được nghiệm thu.

Chỉ cập nhật trạng thái hoàn thành khi có kết quả chạy, phiên bản và người kiểm tra. Các trạng thái đã ghi trong phần vận hành được kế thừa từ danh sách trước và cần đối chiếu với lần nghiệm thu cuối.


