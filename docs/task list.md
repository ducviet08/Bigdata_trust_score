# Task list hoàn thiện Enterprise Data Trust Scoring

## 1. Mục đích và cách dùng

Danh sách này đối chiếu mã hiện tại với đề **Subject 19 – Enterprise Data Trust Scoring**. Chỉ giữ `trust_workspace/` làm ứng dụng và luồng sản phẩm đang phát triển. Mã Portal cũ đã được loại khỏi nhánh; stack Docker cũ trên máy local đã dừng và PostgreSQL/image/volume được giữ nguyên. Stack mới vẫn chạy độc lập; project GCP không bị thay đổi. Dữ liệu trong `data/` được giữ nguyên.

Trạng thái ban đầu trong tài liệu là **Cần xác minh** trừ khi có bằng chứng chạy/test/deploy được lưu. Mã tính năng hoặc test case có trong repo chứng minh rằng code được viết, nhưng không chứng minh test pass trên bản cuối hoặc tính năng đang hoạt động trên GCP.

### Trạng thái sử dụng

- `[ ] Chưa làm`
- `[~] Đang làm / có nền nhưng còn khoảng trống`
- `[x] Đã nghiệm thu bằng bằng chứng cụ thể`
- `P0` chặn độ đúng hoặc an toàn; `P1` cần để đáp ứng mục tiêu/đầu ra đề; `P2` nâng chất lượng sau khi baseline đạt.

Task chỉ được đánh dấu `[x]` khi có artifact/evidence nêu ở cột nghiệm thu, không chỉ vì đã merge code.

## 2. Ưu tiên hoàn thiện hệ thống hiện tại

Execution ZIP ngày 03/12/2026 là lỗi dữ liệu thử cũ theo xác nhận của nhóm; lưu trong tài liệu kiểm kê để tham khảo nếu tái hiện, không coi là blocker hiện tại.

### P0.1 — Hoàn tất hồ sơ domain rules-based (đang triển khai)

- [~] UI yêu cầu chọn `finance_banking` hoặc `healthcare`; version và profile giữ lựa chọn.
- [~] Scorer chọn vector trọng số theo domain, report lưu domain/policy/vector; so sánh lịch sử có xét domain và policy.
- [ ] Xác minh bằng chạy thực tế rằng 9 chiều nhận đúng vector, tổng từng vector là 100%, domain chưa phân loại không được đánh dấu assessed.
- [ ] Nhóm/giảng viên duyệt các baseline; trọng số hiện tại là giả thuyết prototype, không phải chuẩn pháp lý/ngành.
- **Nghiệm thu:** lưu hai report thử hoặc JSON với domain/policy/vector đúng; xác nhận version/history cũ không bị sửa; đánh giá thiếu bằng chứng vẫn hiển thị provisional.

### P0.2 — Chứng minh rules-based end-to-end

- [ ] Chạy local với dữ liệu nhỏ, tổng hợp/được phép: upload → profiling → evidence → score → history/report.
- [ ] Tính tay ít nhất một trường hợp và so khớp 9 dimension, score, coverage, status, blockers.
- [ ] Khi local đạt, chạy cùng kịch bản trên GCP; ghi version/run ID, commit/image revision, log và report đã loại thông tin nhạy cảm.
- **Nghiệm thu:** có thể lặp lại quy trình và giải thích các điểm số.

### P0.3 — Khóa triển khai và runbook GCP

- [ ] Hoàn tất các cấu hình còn `chưa xác minh` trong tài liệu kiểm kê Cloud: revision/image, service/job, IAM/IAP, bucket, Firestore, Artifact Registry.
- [ ] Xác nhận quyền tối thiểu, xử lý lỗi/retry, rollback và hướng dẫn thành viên mới.
- [ ] Không chạy deploy script chỉ để đọc cấu hình; script thay đổi tài nguyên Cloud.
- **Nghiệm thu:** inventory có ngày/URL/revision và runbook khớp Console, không chứa secret/PII.

> Thứ tự gấp: P0.1 kiểm chứng domain scoring → P0.2 luồng hoàn chỉnh → P0.3 GCP/vận hành → báo cáo/demo. ML để sau baseline rules-based.
## 3. Hiện trạng so với yêu cầu Subject 19

| Yêu cầu đề | Trạng thái repo khi rà | Việc cần để đóng | Bằng chứng nghiệm thu |
|---|---|---|---|
| Mô hình đa chiều 9 tiêu chí | `[~]` `model.py` có 9 chiều và baseline trọng số theo 2 domain; chưa nghiệm thu tính toán end-to-end | Chuẩn hóa đặc tả, nguồn evidence, trạng thái thiếu/N/A, versioning và validation | Rubric đã duyệt; test formula; kết quả lưu model/policy version |
| Phân loại domain và policy theo ngành | `[~]` UI/API/version/profile đã có domain và trọng số baseline theo domain; chưa được kiểm chứng end-to-end hoặc duyệt nghiệp vụ | Kiểm chứng công thức, enum purpose, version hóa metadata policy đầy đủ và phê duyệt trọng số | UI/API/profile/report lưu đúng domain, vector và policy; history không so chéo domain như tương đương |
| Tính quality, provenance, freshness, security, governance | `[~]` Có profiling và evidence một phần | Hoàn chỉnh rules theo mục đích/dataset; tăng xác minh tự động; ghi rõ giới hạn | Golden dataset + báo cáo từng phép đo và evidence |
| Tổng hợp score giải thích được | `[~]` Có score, coverage, detail và JSON | Kiểm thử công thức, đầu vào bất thường, trace weight và UI giải thích | Tính tay khớp report; lưu numerator/denominator/source/weights |
| Phát hiện suy giảm đáng kể | `[~]` Có compare và threshold trong code/README | Kiểm thử cùng cấu hình, cấu hình khác, score drop, coverage drop, no baseline | Bộ scenario và log alert chính xác/không alert |
| So sánh rule-based với learning-based | `[ ]` Workspace hiện là rules-based; chưa thấy scorer học máy | Ưu tiên hoàn thiện/đánh giá rules-based trước; ML là stretch task nếu còn thời gian và có labels phù hợp. Vì đề nêu so sánh, nếu không làm phải ghi rõ gap và xin giảng viên chấp thuận phạm vi | Báo cáo metric, split strategy, model card; không lấy synthetic làm incident thật |
| Đánh giá liên hệ với sự cố đã biết | `[ ]/[~]` Có form incident, chưa thấy phân tích correlation trên nhãn thực | Có incident register/labels chuẩn; liên kết score trước sự cố và đánh giá thống kê | Dataset/evidence có nhãn, notebook/script, metric, giới hạn và kết luận |
| Prototype | `[~]` Workspace có upload/profile/score/history | Kiểm thử end-to-end trên GCP và UX/error/recovery | Video/ảnh hoặc biên bản demo + version/run IDs và report tải xuống |
| Solution specification | `[~]` Có `dac-ta-data-trust-scoring.md` dạng đề xuất | Cập nhật theo kiến trúc và code thực, phân biệt implemented/proposed | Đặc tả review xong, trace được với tính năng |
| README build/deploy/configure/operate/use | `[~]` README root và Workspace có hướng dẫn; có điểm local/GCP cần đồng bộ | Chốt một README chính, bổ sung deployment đang chạy, troubleshooting, security, data, restore | Thành viên mới làm theo checklist được; deployment evidence |
| Báo cáo LaTeX tiếng Việt >=20 trang IEEE 2 cột | `[ ]` Chưa thấy `.tex`/PDF trong repo rà soát | Viết, build, kiểm tra số trang/template, nội dung bám kết quả | `.tex`, bibliography/assets, PDF >=20 trang; build reproducible |
| PPTX khoảng 30 phút | `[ ]` Chưa thấy `.pptx` trong repo rà soát | Thiết kế deck và kịch bản demo | `.pptx`, agenda/timing, demo rehearsal |

## 4. Workstream A — Chốt phạm vi, rubric và tính đúng của score (P0)

**Mục tiêu:** mọi điểm có công thức kiểm chứng được; không biến “không biết” thành “đạt”; điểm phù hợp với mục đích sử dụng.

### A1. Chốt ứng dụng và phạm vi nghiệm thu

- [ ] Xác nhận deployment GCP đang chạy đúng Workspace `trust_workspace/`.
- [ ] Ghi service URL (nếu chia sẻ nội bộ), project/region, commit/image digest, Cloud Run service/job, store, IAP policy. Không ghi secret vào tài liệu.
- [x] Đã chọn Workspace làm ứng dụng duy nhất; code Portal legacy đã gỡ, stack Docker cũ đã dừng, dữ liệu đầu vào và volume PostgreSQL legacy được giữ nguyên.
- [ ] Chốt bộ dữ liệu thử nghiệm và mục đích (ví dụ Olist doanh thu). Với `data_100k`, chuẩn hóa JSONL lồng trước upload và chỉ dùng dữ liệu đã được phép/ẩn danh.
- **Nghiệm thu:** sơ đồ deployment thực tế được đối chiếu console/gcloud và Cloud Logging; ghi ngày kiểm tra, commit/image ID, người kiểm tra. Nếu không có quyền kiểm tra thì ghi rõ “deployment do nhóm xác nhận, chưa kiểm chứng độc lập”.

### A2. Đóng băng hợp đồng dữ liệu chấm

- [ ] Chuẩn hóa schema check/result: `dimension`, `check_code`, `status`, `score`, `coverage`, `numerator`, `denominator`, `scope`, `weight`, `evidence_source`, `observed_at`, `expires_at`, `reason`.
- [ ] Chuẩn hóa enum: PASS/FAIL hoặc VALID/INVALID (chọn một), MISSING/UNKNOWN, STALE, ERROR, NOT_APPLICABLE; định nghĩa ý nghĩa và cách đi vào mẫu số.
- [ ] Mỗi lần evaluation đóng băng dataset version, profile/run ID, model/policy version, evidence snapshot, purpose, engine và thời điểm.
- [ ] Chốt rounding, đơn vị (0–1 hay 0–100), quy tắc trọng số và cách xử lý dimension không áp dụng.
- **Nghiệm thu:** JSON schema hoặc ví dụ version-controlled; API/UI/model dùng cùng field; test từ JSON mẫu xác nhận parse/render đúng.

### A3. Viết rubric chín chiều đã duyệt

- [ ] Với mỗi check ghi câu hỏi nghiệp vụ, công thức, áp dụng cho bảng/dataset/platform, nguồn evidence, người chịu trách nhiệm, sample size, hạn evidence.
- [ ] Chốt baseline trọng số theo domain (vector legacy 30/10/10/10/10/10/5/5/10 chỉ dành cho unclassified), nội bộ của Quality, ngưỡng sử dụng/cảnh báo và cách hiệu chỉnh.
- [ ] Chốt N/A theo mục đích. Ví dụ snapshot lịch sử có thể N/A về lịch cập nhật định kỳ nhưng vẫn ghi lý do; không mặc định mọi static data là tốt.
- [ ] Phân biệt score (mức đạt trên phần đo được), coverage (trọng số đo được) và suitability/blocking (được dùng cho purpose nào).
- **Nghiệm thu:** rubric được nhóm/giảng viên duyệt; dùng số mẫu tính tay để đối chiếu với code; lưu rationale của trọng số và ngưỡng.

### A3.1. Bổ sung phân loại dữ liệu đầu vào và hồ sơ ngành (P0)

- [ ] Thêm `domain_profile` enum bắt buộc khi tạo version: `finance_banking`, `healthcare`, `unclassified`; không phân loại tự động từ tên file/cột/PII.
- [ ] Tách `purpose` thành lựa chọn phù hợp domain, tối thiểu `risk_reporting`, `payment_operations`, `clinical_operations`, `research_historical`; cho phép mô tả bổ sung nhưng purpose chính phải là enum để so sánh run.
- [ ] Lưu `domain_profile_id`, `domain_profile_version`, `purpose`, `weight_vector`, `rule_set_version`, actor/created_at/reason trong dataset version/evaluation; profile immutable theo version.
- [ ] Xác định rõ “unclassified”: chặn chấm production cho tới chọn profile, hoặc dùng neutral profile với status provisional. Không âm thầm dùng weights ngành bất kỳ.
- [ ] Chuyển các profile thành YAML/JSON có schema và validation; mỗi vector chứa đúng 9 dimension, không âm, tổng 100% (hoặc 1.0 thống nhất); sửa policy chỉ tạo version mới.
- [ ] Thêm bước chọn domain/purpose vào intake UI và API; hiển thị profile/version được áp dụng trước khi bấm chấm; cho phép sửa bằng cách tạo evaluation version mới, không ghi đè history.
- [ ] History comparison chỉ đánh dấu comparable nếu domain profile, purpose, model/rule version, policy weights, data scope và điều kiện coverage tương thích.
- [ ] Thêm test profile selection, invalid/unknown profile, weights sum, policy version changes, comparison cross-domain; kiểm tra dashboard hiện domain và weights thực dùng.
- **Nghiệm thu:** request → metadata → worker → score report → UI/history cùng ghi đúng domain/purpose/profile version; tài khoản/QA có thể xác nhận hai loại dữ liệu nhận hai vector khác nhau; audit lại được weights đã dùng cho kết quả cũ.

### A3.2. Baseline trọng số ngành đề xuất (cần phê duyệt/hiệu chỉnh)

Các vector sau là giả thuyết ban đầu cho rules-based prototype, không phải chuẩn pháp lý/ngành. [BCBS 239](https://www.bis.org/publ/bcbs239.htm) định hướng chất lượng, đầy đủ, kịp thời của dữ liệu báo cáo rủi ro ngân hàng; [HHS Security Rule](https://www.hhs.gov/hipaa/for-professionals/security/laws-regulations/index.html) mô tả bảo mật ePHI dựa trên confidentiality, integrity, availability và safeguards theo risk. Các tài liệu không đặt ra những con số dưới đây.

| Dimension (mã Workspace) | Finance – banking | Healthcare | Giải thích khác biệt |
|---|---:|---:|---|
| `quality` | 25% | 25% | Nền tảng ở cả hai ngành; lỗi trường, khóa hay tính hợp lệ làm sai downstream decisions. |
| `lineage` | 10% | 10% | Cần truy vết nguồn/biến đổi trong audit, đối soát và tái lập. |
| `provenance` | 10% | 10% | Cần nguồn và snapshot có định danh; hash không tự chứng minh publisher identity. |
| `freshness` | **15%** | 10% | Banking risk/reporting thường nhạy với cut-off và hạn báo cáo; health cũng quan trọng nhưng thay đổi mạnh theo clinical vs historical use. |
| `security` | 10% | **15%** | Ưu tiên cao hơn trong baseline healthcare do rủi ro lộ/đổi/mất khả dụng thông tin sức khỏe nhạy cảm; không phải “HIPAA weight”. |
| `access` | 10% | 10% | Cả hai cần least-privilege/policy alignment; cần kiểm tra quyền thực tế, không chỉ attestation. |
| `ownership` | 5% | 5% | Trách nhiệm quản trị cần rõ nhưng không đủ để chứng minh data quality hoặc control effectiveness. |
| `documentation` | 5% | 5% | Cần codebook/định nghĩa/giới hạn để dùng đúng; phải đo khớp schema, không chỉ có URL tài liệu. |
| `incidents` | 10% | 10% | Lịch sử sự cố hỗ trợ phát hiện rủi ro và đánh giá model; cần sổ xác nhận đủ thời kỳ. |
| **Tổng** | **100%** | **100%** | |

- [ ] Nhóm và giảng viên duyệt vector; ghi người duyệt, ngày và lý do. Nếu chưa có bằng chứng hiệu chỉnh, gắn nhãn `proposed baseline`.
- [ ] Viết sensitivity analysis: thay một weight ±5 điểm phần trăm (bù từ dimension khác) xem thứ hạng/khuyến nghị dataset đổi thế nào.
- [ ] Thử profile theo purpose; nếu `clinical_operations` cần freshness cao hơn `research_historical`, định nghĩa version/context-specific weights hoặc rule applicability có giải thích. Không để một profile healthcare bao trùm hết các use case như nhau mà không nêu caveat.
- [ ] Chốt tiêu chí hiệu chỉnh về sau: expert elicitation + known incidents + cost of false pass/false alert + sensitivity; tránh fit weights trên cùng tập test dùng để báo cáo.
- **Nghiệm thu:** cả hai vectors cộng 100%; config version hóa; sensitivity table và rationale trong report; dashboard/report cho biết profile và weights; người dùng có thể giải thích từng chênh lệch.

### A4. Kiểm định Quality và profiling

- [ ] Tạo bảng nhỏ golden có expected row/column/null/blank/duplicate/key/FK/validity counts biết trước.
- [ ] Xác nhận uniqueness theo composite key, null key, blank key, duplicate full row và duplicate key được tách nghĩa.
- [ ] Xác nhận completeness mẫu số là số ô áp dụng, không nhầm số dòng; trường required không được cấu hình phải là UNKNOWN chứ không pass.
- [ ] Xác nhận validity bao gồm parse fail, out-of-domain, NaN/Infinity, ngày sai, dấu âm theo rule; báo tử số/mẫu số.
- [ ] Xác nhận FK chỉ tính trên child key không null/blank, phân biệt missing parent table với 0% pass; mỗi quan hệ chỉ tính một lần trong dataset aggregate.
- [ ] Kiểm thử bảng rỗng, chỉ header, thiếu cột, header trùng, cột nhiều kiểu, số 0 đầu, Unicode, CSV sai quote, JSONL sai dòng, Parquet/Excel/ZIP giới hạn.
- [ ] Kiểm tra gợi ý key/relationship không được sử dụng cho điểm trước khi người dùng xác nhận.
- **Nghiệm thu:** expected counts khớp độc lập với SQL/Python reference nhỏ; regression tests pass trên DuckDB (engine cloud) và SQLite nếu còn hỗ trợ; kết quả lưu phạm vi, count, rule version. Chỉ chạy test trên dữ liệu riêng tư đã được phép.

### A5. Rà tính toán/tổng hợp model

- [ ] Viết test tính tay cho một dimension có pass, fail, missing, stale, error, N/A.
- [ ] Viết test aggregate nhiều bảng với table weights, shared evidence và relationship rules; chứng minh shared evidence không bị nhân bản ngoài ý muốn.
- [ ] Xác minh coverage denominator là tổng trọng số áp dụng; numerator là trọng số evidence hợp lệ/đã đánh giá; chứng minh N/A loại khỏi cả hai.
- [ ] Xác minh điểm tổng khi coverage thấp luôn gắn provisional/insufficient status; không hiển thị 100 như “hoàn toàn tin cậy”.
- [ ] Kiểm thử invalid weights (âm, NaN, tổng sai), score ngoài [0,100], denominator 0, no checks, policy version thay đổi.
- [ ] Kiểm thử block criteria theo purpose; khóa không hợp lệ cần biết là “fail” hay chỉ “unknown”.
- **Nghiệm thu:** output model khớp bảng tính tay trong sai số rounding đã chốt; score decomposition giải thích được contribution/lost points; cấu hình/version được lưu.

### A6. Hoàn thiện từng tiêu chí quản trị

- [ ] **Lineage:** ghi source/input IDs → transforms/jobs → output/profile IDs, run ID, code/model version; nhập upstream evidence có reference và verification state.
- [ ] **Provenance:** tách URL được khai báo, metadata lấy được, snapshot nhận dạng, checksum khớp, publisher identity xác thực. Không suy ra trust publisher chỉ từ URL hoặc hash.
- [ ] **Freshness:** cấu hình business timestamp + schedule/SLA + timezone; tính độ trễ theo observed time; kiểm tra null/future/out-of-order; snapshot static N/A có lý do. Code hiện đang dùng counts nhập tay, nên hoàn thiện trước khi khẳng định tự động.
- [ ] **Security:** chốt checklist controls theo phạm vi (GCS bucket, encryption, public access, retention…); trạng thái unobservable/permission denied là unknown, evidence có tuổi/hạn.
- [ ] **Access compliance:** cấu hình role-resource-action; kiểm tra quyền trực tiếp và inherited nếu API cho phép; test member allowed và unauthorized denied. Hiện kiểm tra public binding hẹp không tương đương kiểm toán quyền toàn diện.
- [ ] **Ownership:** owner/steward, liên hệ, ngày xác nhận, nguồn xác thực/registry; empty/invalid/inactive owner không được coi là pass.
- [ ] **Documentation:** checklist purpose/schema/columns/units/keys/limits; đối chiếu với version hiện tại, tính tỷ lệ hoàn thành. Tham chiếu tài liệu tồn tại chưa chứng minh tài liệu đúng.
- [ ] **Incident history:** chuẩn hóa incident ID, dataset scope, occurred_at, known_at, severity, open/resolved, resolution; xác nhận registry coverage và cửa sổ thời gian.
- **Nghiệm thu cho từng tiêu chí:** có case PASS, FAIL, UNKNOWN, STALE (nếu áp dụng), N/A; report nêu nguồn và thời gian evidence; test score/coverage expected.

### A7. Sửa và xác minh incident formula (P0)

- [ ] Đối chiếu công thức code với README/spec. Code hiện tính penalty từ counts/severity và open count nhưng chưa lọc incident list theo 90 ngày; chọn một định nghĩa chính thức và áp dụng nhất quán.
- [ ] Tính penalty chỉ từ incident records đủ thông tin, theo cửa sổ đã chốt; áp dụng severity/resolution/open multiplier theo rubric; idempotency/chống trùng ID.
- [ ] Xác nhận `register_complete` đúng nghĩa: nguồn bao phủ đầy đủ kỳ/scope, không chỉ do người nộp tích checkbox.
- [ ] Test incident tại ranh giới cửa sổ, trước/sau snapshot time, known_at tương lai, resolved/open, duplicate ID, missing register, severity boundary.
- **Nghiệm thu:** bảng expected penalty và report thực tế khớp; có ví dụ incident ngoài cửa sổ không ảnh hưởng score; tài liệu và code dùng cùng cửa sổ/công thức.

## 5. Workstream B — Phát hiện suy giảm và đánh giá bằng sự cố (P0/P1)

**Mục tiêu:** đáp ứng hai yêu cầu nghiên cứu còn thiếu: detect degradation và evaluate correlation với known incidents; tạo so sánh rule-based/learning-based nếu có nhãn phù hợp.

### B1. Chuẩn hóa so sánh lần chấm và cảnh báo

- [ ] Xác định điều kiện hai run comparable: cùng dataset lineage/version hoặc chính sách so sánh, purpose, rule/model version, table scope, weights và bằng chứng tương thích.
- [ ] Báo riêng score delta và coverage delta; không báo score degradation nếu delta coverage giải thích thay đổi do thêm evidence.
- [ ] Kiểm tra ngưỡng hiện nêu trong Workspace README (5 điểm score; 10 điểm phần trăm coverage) bằng cấu hình version hóa; ngưỡng cũ Portal (10/15) không được lẫn vào Workspace.
- [ ] Chọn baseline: run trước hay run gốc được chỉ định; xử lý khi đổi rule/model/weights hoặc không có baseline.
- [ ] Cảnh báo phải kèm dimension/check contribution, run IDs và thời gian; không alert khi không comparable.
- **Nghiệm thu:** ma trận test gồm giảm score dưới/trên ngưỡng, coverage giảm, score giảm do coverage thay đổi, config changed, no baseline; UI và API cùng kết luận.

### B2. Xây incident dataset/evaluation set

- [ ] Kiểm kê nguồn incident thật mà nhóm được phép sử dụng; nếu không có, liên hệ giảng viên/chủ dữ liệu để xin label/sample.
- [ ] Định nghĩa nhãn: incident type, dataset, time occurred/known, severity, scope, resolution, antecedent window; ghi missingness và label provenance.
- [ ] Liên kết các điểm/rule outputs theo thời điểm **trước** incident; tránh dùng hậu quả/biết sau vào feature của lần chấm.
- [ ] Tách synthetic fault injection (missing, duplicate, FK orphan, invalid domains, access failure) khỏi incident thật, gắn nguồn `synthetic`.
- [ ] Kiểm tra lệch lớp, duplicate events, thay đổi định nghĩa severity và dataset leakage.
- **Nghiệm thu:** data dictionary, sampling protocol, record count, lineage, label audit sample; không có PII trái phép; synthetic và real counts báo riêng.

### B3. Đánh giá liên hệ score với known incidents

- [ ] Chốt câu hỏi trước phân tích: score thấp có liên quan tới incident trong horizon xác định không? Dimension nào hữu ích? Có dự báo trước sự cố không?
- [ ] Chọn unit phân tích (dataset-run/time window); định nghĩa positive/negative và exposure window trước khi xem kết quả.
- [ ] Dùng thống kê phù hợp cỡ mẫu/loại nhãn: phân phối/CI, rank/association hoặc precision-recall/AUC nếu bài toán phân loại và mẫu đủ; không chọn metric sau khi nhìn số để tạo kết luận tốt.
- [ ] Báo uncertainty, sample size, class imbalance, missing incident register, confounders và giới hạn generalization.
- [ ] Nếu chỉ có injection, đặt tên là fault-injection evaluation; không ghi “correlation with known real incidents”.
- **Nghiệm thu:** script/notebook tái tạo bảng/hình; kết quả ghi seed và dataset version; kết luận có mức độ bằng chứng, không khẳng định causal khi chỉ là tương quan.

### B4. So sánh Rule-based với Learning-based (P2 — làm nếu đủ thời gian/dữ liệu)

Rules-based là baseline và ưu tiên bắt buộc của nhóm trong giai đoạn đầu. Subject 19 vẫn ghi yêu cầu so sánh learning-based; vì vậy đây là stretch task theo thứ tự triển khai, nhưng không được báo cáo là hoàn tất nếu chưa làm. Nếu thiếu thời gian/incident labels, ghi rõ là gap và xin giảng viên chấp thuận phạm vi bàn giao.

- [ ] Chọn baseline rule-based hiện có, version và policy cố định.
- [ ] Xác định nhãn đủ điều kiện và feature chỉ từ thông tin có trước thời điểm dự đoán; nếu sample không đủ, không huấn luyện mô hình production giả tạo.
- [ ] Tạo baseline ML đơn giản, pipeline preprocessing, split theo thời gian/dataset group; ngăn leakage giữa versions của cùng dataset.
- [ ] Đánh giá cùng test set/label horizon và class balance; so precision/recall, PR-AUC, calibration, false alert rate, explainability, latency.
- [ ] Ghi model card: intended use, dataset, exclusions, threshold, limitations, reproducibility.
- [ ] Giữ ML ở experimental mode; rule-based tiếp tục là production score đến khi có kiểm định/approval.
- **Nghiệm thu:** báo cáo so sánh công bằng trên cùng data/split; nếu không đủ incident labels, deliverable là feasibility analysis và kế hoạch thu thập dữ liệu, nêu rõ chưa thể kết luận ML tốt hơn.

## 6. Workstream C — Độ bền hệ thống, GCP, bảo mật và vận hành (P0/P1)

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

## 7. Workstream D — Sản phẩm dùng được và deliverables môn học (P1)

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
- [ ] Nêu yêu cầu dữ liệu/format/giới hạn và cách flatten JSON nested; cảnh báo PII; cách chuẩn bị Olist/data_100k.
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

## 8. Kế hoạch thực hiện theo mốc và phụ thuộc

### Mốc 0 — Xác minh và khóa scope

**Trước khi sửa:** hoàn tất A1 và C1; chọn sản phẩm chính, dataset được phép, deployment thật, deadline, rubric owner. Kết quả là sơ đồ hiện trạng và danh sách gaps đã được nhóm duyệt.

### Mốc 1 — Định nghĩa contract/rubric

Làm song song A2/A3 với schema kết quả. Không bắt đầu thay đổi lớn UI/scoring cho tới khi thống nhất dimension codes, statuses, weights, coverage, evidence model và versioning. Bàn giao JSON examples.

### Mốc 2 — Độ đúng và bằng chứng

Ưu tiên A4/A5/A6/A7 bằng golden data, independent expected values và rule-specific tests. Chỉ sau khi công thức ổn mới thay UI hoặc tạo phân tích thực nghiệm dựa trên điểm.

### Mốc 3 — Cloud reliability và integration

Chạy C2/C3/C4 trên môi trường/staging đã được nhóm cấp quyền; đưa các chức năng lên deployment qua quy trình image version/rollback. Nghiệm thu end-to-end trên GCP, không chỉ local.

### Mốc 4 — Đánh giá đề bài

Hoàn tất B1-B3 trước: phát hiện suy giảm và đánh giá với incident labels đã biết (nếu có dữ liệu được phép). B4 là stretch task sau rules-based. Nếu chưa có incident labels thật hoặc chưa đủ thời gian, ghi rõ chưa hoàn tất yêu cầu so sánh ML/correlation, bàn với giảng viên về nguồn dữ liệu/phạm vi thay thế; không đổi tên fault injection thành sự cố thực.

### Mốc 5 — Đóng deliverables

Hoàn thiện D1-D5, traceability matrix và rehearsal. Chỉ đánh dấu done khi artifacts đã build và kết quả khớp implementation cuối.

## 9. Phân công 4 người theo workstream (không chia theo layer)

Thành viên vẫn có thể sửa nhiều tầng code để hoàn tất workstream; mỗi task có một người chịu trách nhiệm chính (DRI) và ít nhất một reviewer.

| Người | DRI | Task chính | Reviewer chéo |
|---|---|---|---|
| **Người 1 — Trust model/accuracy** | A2–A7, đặc biệt rubric, coverage, incident formula, model version | Chốt định nghĩa/công thức; phối hợp code+test; cung cấp ví dụ tính tay | Người 2 review counts/FK; Người 3 review evidence semantics |
| **Người 2 — Dataset/profiling/lineage** | A4 + phần lineage/provenance/freshness của A6; bộ dữ liệu và golden cases | Xác nhận dữ liệu/quan hệ, expected counts, source matching và benchmark | Người 1 review score impact; Người 4 review claims/report |
| **Người 3 — Evidence/governance/security/incident data** | Phần security/access/ownership/docs/incidents của A6; B2 và C4 | Chốt evidence sources, access/privacy checklist, incident register và label quality | Người 1 review cách quy đổi score; Người 4 review trình bày/traceability |
| **Người 4 — Evaluation/GCP integration/deliverables** | B1/B3/B4, C1–C3 integration, D1–D5 và traceability | Xác minh deployment thật, điều phối demo, reproducible experiments, đặc tả/README/report/slides | Người 1 review model claims; Người 2/3 ký xác nhận số liệu thuộc workstream |

**Chia task nhỏ để làm song song:**

- Người 1 chuẩn bị rubric + JSON contract; Người 2 độc lập lập expected metrics cho golden CSV; Người 3 lập evidence/incident data dictionary; Người 4 kiểm kê deployment và tạo traceability table.
- Khi ba artifact đầu và deployment inventory được duyệt, Người 1 triển khai rubric; Người 2 hoàn thiện profiling; Người 3 hoàn thiện evidence workflow; Người 4 có thể làm khung report/UI theo contract mẫu.
- Tích hợp bằng PR nhỏ. Một PR chỉ có một mục tiêu; người sở hữu contract review mọi thay đổi schema. Không cùng sửa các test/model file nếu không thống nhất trước.

## 10. Ma trận chứng minh hoàn thiện

| Claim cần chứng minh | Artifact/evidence tối thiểu | Tiêu chuẩn đạt |
|---|---|---|
| Score formula đúng code | Rubric, tính tay, unit tests, report JSON có weight/contribution | Công thức triển khai khớp đặc tả và kết quả độc lập trong rounding tolerance |
| Profiling đúng | Golden CSV/JSON/Parquet nhỏ + expected row counts và anomaly counts | DuckDB output khớp reference; mọi edge case cốt lõi có test |
| Chín chiều đủ trạng thái | Test PASS/FAIL/UNKNOWN/STALE/N/A và UI screenshots/report | Không tiêu chí nào bị âm thầm pass khi chưa có evidence |
| Suy giảm được phát hiện | Comparable/non-comparable run scenarios + alert logs | Alert đúng threshold; không cảnh báo sai khi policy/coverage thay đổi ngoài điều kiện |
| Chạy trên GCP | Revision/image digest, Job execution, Firestore/GCS object refs, Cloud logs | Upload-profile-score-export chạy từ đầu đến cuối trên revision nghiệm thu |
| Access/security đúng phạm vi | IAP allow/deny, bucket/IAM state, checklist kiểm soát đã đọc | Chỉ claim đúng những quyền/controls đã kiểm tra; unknown được giữ unknown |
| Tương quan incident | Incident label protocol + paired score timeline + statistical report | Có nhãn thật được phép, chống leakage, cỡ mẫu/uncertainty được báo cáo; nếu thiếu thì kết luận giới hạn |
| Rule vs ML | Same temporal test set, metrics, baseline and model card | So sánh công bằng; ML không được tuyên bố vượt trội chỉ từ train score hoặc synthetic-only |
| README/deploy | Fresh-start walkthrough, command/output, rollback/runbook | Người khác thao tác thành công theo tài liệu |
| LaTeX/PPTX | Source/PDF build log, page/template check, rehearsal timing | Báo cáo tiếng Việt >=20 trang IEEE hai cột; slide khoảng 30 phút; numbers consistent |

## 11. Definition of Done toàn dự án

Chỉ kết luận dự án đáp ứng đầy đủ yêu cầu sau khi tất cả điều kiện sau được thỏa mãn:

- [ ] Ma trận Subject 19 không còn dòng chưa có artifact hoặc có lý do/ngoại lệ được giảng viên chấp thuận.
- [ ] Chín chiều được đặc tả, tính toán, giải thích và có trạng thái thiếu/N/A/vi phạm đúng nghĩa.
- [ ] Formula/profile correctness được chứng minh bằng expected data độc lập và test trên engine dùng ở GCP.
- [ ] Score degradation được kiểm tra end-to-end trên GCP với comparable và non-comparable runs.
- [ ] So sánh learning-based và đánh giá với known incidents có dữ liệu nhãn hợp lệ; nếu không có nhãn thực, giới hạn được công bố và giảng viên chấp thuận phạm vi thay thế.
- [ ] Không có dữ liệu cá nhân chưa được phép trong demo, logs, report artifacts hoặc bucket dùng chung.
- [ ] README build/deploy/configuration/operation/usage khớp deployment thực và có rollback/troubleshooting.
- [ ] Đặc tả, LaTeX 20+ trang, PDF và PPTX được lưu, build/review và cùng mô tả đúng một phiên bản sản phẩm.
- [ ] Lần nghiệm thu cuối ghi ngày, commit/image digest, engine, dataset version, run IDs, test logs và người review.
- [ ] Domain classification và versioned weights được nghiệm thu: healthcare và finance/banking chọn đúng profiles; unknown domain không tự nhận profile; lịch sử lưu nguyên vector đã dùng.
