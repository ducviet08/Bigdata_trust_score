# Lấy và ghi nhận cấu hình triển khai trên Google Cloud

Tài liệu này hướng dẫn nhóm kiểm tra cấu hình đang có trên Google Cloud Console, đối chiếu với workspace mới tại `http://localhost:8080/`, và lưu lại thông tin đủ để cả nhóm hiểu hệ thống. Các bước bên dưới là **chỉ đọc**. Không bấm Deploy, Redeploy, Delete, Run job, Edit, Save hoặc thay đổi IAM trong lúc kiểm kê.

## 1. Thông tin đã xác nhận

Quan sát Cloud Console ngày **16/12/2026** trong project đang chọn:

| Mục | Giá trị quan sát được |
|---|---|
| Tên project | `Bigdata` |
| Project ID | `bigdata-project-group08` |
| Project number | `189984741607` |
| Cloud Run region | `asia-southeast1` |
| Service | `trust-workspace` — trạng thái healthy/Available |
| URL service | `https://trust-workspace-189984741607.asia-southeast1.run.app` |
| Cloud Run Job | `trust-workspace-worker` — trạng thái Unavailable; Cloud Console hiển thị resource có lỗi |
| Execution/log lỗi gần nhất được người dùng cung cấp | `trust-workspace-worker-n555s`, 03/12/2026 16:00:51 ICT; worker ném `ValueError` khi bung ZIP |
| Lần cập nhật hiển thị | Cả service và job đều ghi 03/12/2026; đây là thời điểm resource được cập nhật, không chứng minh lần chạy job thành công |

Project ID ở URL Cloud Console cũng là `bigdata-project-group08`. Khi kiểm tra, luôn nhìn project selector ở đầu trang để tránh xem nhầm project `bigdata-lab1-group08`.

### Cấu hình dự kiến trong mã nguồn, chưa đồng nghĩa với cấu hình đang chạy

`trust_workspace/deploy.sh` là script triển khai có thể tạo/cập nhật tài nguyên, không phải bản dump cấu hình Cloud hiện tại. Script dự kiến dùng Artifact Registry repository `trust-workspace`, bucket `${PROJECT_ID}-trust-workspace-v1`, Firestore `(default)`, hai service account `trust-workspace-web` và `trust-workspace-job`, Cloud Run service `trust-workspace`, job `trust-workspace-worker`, IAP và region `asia-southeast1`. Job dự kiến 1 task/parallelism 1, 2 CPU, 4 GiB, timeout 3600 giây; service dự kiến 1 CPU, 512 MiB, min 0/max 2 instance và port 8080. **Chưa xác minh các thông số đó có khớp cấu hình thật trên Cloud không.**

Không chạy `deploy.sh` để “lấy cấu hình”: script bật API, tạo IAM/service account, bucket, database, build image và triển khai service/job; các thao tác này làm thay đổi tài nguyên và có thể phát sinh chi phí.

## 2. Làm từng bước trong Cloud Console

### Bước 1 — Chọn đúng project

1. Mở [Google Cloud Console](https://console.cloud.google.com/).
2. Bấm project selector trên thanh đầu trang.
3. Chọn `Bigdata`, ID `bigdata-project-group08`.
4. Trước mỗi trang dịch vụ, kiểm tra project selector vẫn hiển thị Bigdata.

### Bước 2 — Ghi cấu hình Cloud Run service

1. Mở [Cloud Run services của project](https://console.cloud.google.com/run/services?project=bigdata-project-group08).
2. Mở `trust-workspace`.
3. Ghi URL, region, trạng thái, revision đang nhận traffic và tỷ lệ traffic.
4. Mở các thẻ **Revision History**, **Containers**, **Networking**, **Security**, **Scaling**, **YAML**. Chỉ đọc thông tin.
5. Ghi các trường sau (không chép giá trị bí mật):
   - image đầy đủ và tag/digest; revision;
   - CPU, memory, container port, request timeout, concurrency;
   - minimum/maximum instances, ingress;
   - service account runtime;
   - cách xác thực/IAP, quyền truy cập công khai hay yêu cầu đăng nhập;
   - tên biến môi trường (ví dụ `BACKEND`, `RAW_BUCKET`, `WORKER_JOB`, `IAP_AUDIENCE`), nhưng **không ghi secret value**.
6. Nếu một giá trị không thấy, ghi `chưa xác minh`, không suy từ `deploy.sh`.

### Bước 3 — Kiểm tra Cloud Run Job (ưu tiên vì đang báo lỗi)

1. Mở [Cloud Run Jobs của project](https://console.cloud.google.com/run/jobs?project=bigdata-project-group08).
2. Chọn `trust-workspace-worker`, xem phần executions/lịch sử.
3. Mở execution thất bại gần nhất và ghi execution ID, thời gian, trạng thái, thông báo lỗi rút gọn và đường dẫn đến logs. Không chép nội dung dữ liệu người dùng hay thông tin nhạy cảm từ logs.
4. Trong cấu hình job, ghi image/revision, region, runtime service account, task count, parallelism, CPU, RAM, timeout, retries, command/arguments và tên biến môi trường (không ghi secret values).
5. Từ execution, mở logs để xác định lỗi thuộc nhóm nào: image/container khởi động, quyền truy cập GCS/Firestore, cấu hình, hay xử lý dữ liệu. Chỉ xem; chưa sửa cấu hình.

### Bước 4 — Kiểm tra các tài nguyên dữ liệu và image

Mở từng trang trong đúng project:

1. [Cloud Storage](https://console.cloud.google.com/storage/browser?project=bigdata-project-group08): ghi tên bucket, location, storage class, uniform bucket-level access, public access prevention và CORS. Không mở/tải dữ liệu thật trong bucket khi chỉ kiểm kê.
2. [Firestore](https://console.cloud.google.com/firestore/databases?project=bigdata-project-group08): ghi database ID, location, edition/mode nếu Console hiển thị.
3. [Artifact Registry](https://console.cloud.google.com/artifacts?project=bigdata-project-group08): ghi repository, format, location, tên image/tag mới nhất và digest. Không xóa tag hoặc image.
4. [IAM service accounts](https://console.cloud.google.com/iam-admin/serviceaccounts?project=bigdata-project-group08): xác minh hai service account web/job có tồn tại; chỉ ghi email tài khoản dịch vụ nếu cần cho vận hành nội bộ. Không tạo key JSON.

### Bước 5 — Đối chiếu với workspace local

1. Workspace local tại `http://localhost:8080/` chạy trên máy bạn; URL này không phải URL Cloud Run.
2. So sánh hành vi và phiên bản mã: xem revision đang chạy trên Cloud Run, rồi so với commit/nhánh đang checkout local. Ghi commit hash/tag nếu biết; không khẳng định hai bản giống nhau chỉ vì cùng tên service.
3. Trong source, xem `trust_workspace/deploy.sh`, `Dockerfile`, `worker.py`, `server.py`, `storage.py`, `workflow.py`, `model.py` và `README.md` để hiểu ý định cấu hình. Mã nguồn cho biết ứng dụng mong đợi gì, Console mới xác nhận tài nguyên Cloud thật.
4. Kiểm tra chức năng bằng dữ liệu tổng hợp nhỏ sau khi đã thống nhất kế hoạch kiểm thử với nhóm. Không tải dữ liệu cá nhân/nhạy cảm lên dịch vụ chỉ để kiểm tra cấu hình.

### Bước 6 — Lưu bằng chứng kiểm kê

Trong bảng ghi nhận nội bộ, điền cột: `tài nguyên`, `giá trị quan sát`, `ngày giờ`, `URL Console`, `bằng chứng (ảnh/log/execution ID)`, `đã đối chiếu với mã nguồn?`, `ghi chú`. Chụp ảnh chỉ chứa phần cấu hình cần chứng minh; che email cá nhân, thông tin định danh, secret, URL ký tạm thời và dữ liệu đầu vào. Lưu ảnh vào thư mục tài liệu nhóm có quyền truy cập phù hợp.

## 3. Mẫu ghi cấu hình sau khi hoàn tất kiểm tra

| Nhóm | Trường cần điền | Giá trị |
|---|---|---|
| Project | ID / region | `bigdata-project-group08` / `asia-southeast1` |
| Web service | URL / status / active revision | Đã xác nhận URL và trạng thái healthy; revision cần kiểm tra |
| Web runtime | image / CPU / RAM / port / timeout / concurrency | Chưa xác minh |
| Web security | IAP / ingress / runtime service account | Chưa xác minh chi tiết; không suy từ script |
| Worker job | status / image / CPU / RAM / timeout / retries | Console báo Unavailable; thông số cần kiểm tra |
| Execution | ID / kết quả / nguyên nhân lỗi | Cần mở execution và logs |
| Storage | bucket / location / access controls / CORS | Chưa xác minh |
| Firestore | database / location | Chưa xác minh |
| Artifact Registry | repository / image digest | Chưa xác minh |
| Đối chiếu local | git commit và image revision tương ứng | Chưa xác minh |

## 4. Nếu muốn dùng gcloud CLI trên máy

Trong phiên kiểm tra hiện tại, lệnh `gcloud` chưa có sẵn trong PowerShell. Có thể kiểm tra trên máy bằng:

```powershell
gcloud --version
gcloud auth list
gcloud config set project bigdata-project-group08
gcloud run services list --region=asia-southeast1
gcloud run jobs list --region=asia-southeast1
```

Các lệnh cuối là truy vấn danh sách, nhưng `gcloud config set project` chỉ đổi cấu hình CLI cục bộ. Để tránh nhầm lẫn, người mới có thể tiếp tục dùng Console theo các bước trên. Cài Google Cloud CLI chỉ từ trang chính thức và đăng nhập bằng tài khoản nhóm được cấp quyền; không chia sẻ access token, key file hoặc mật khẩu.

## 5. Hiện trạng và bước tiếp theo

- Đã xác nhận có Cloud Run service `trust-workspace` healthy và URL của service.
- Đã xác nhận Cloud Run Job `trust-workspace-worker` đang `Unavailable`/có lỗi. Đây là mục cần điều tra đầu tiên; chưa đủ bằng chứng để kết luận nguyên nhân hoặc khả năng xử lý job.
- Ảnh Logs Explorer sau đó cho thấy lỗi cụ thể tại `workflow.py` khi gọi `expand(...)`: `profiling.py` từ chối gói đầu vào với thông báo “Cần tệp bảng ở gốc ZIP, tên riêng biệt và trong giới hạn kích thước.” Đây là lỗi xác thực cấu trúc/kích thước đầu vào; log hiện có **chưa chứng minh** job lỗi do thiếu quyền hoặc cấu hình Cloud Run.
- Giới hạn 32 mục/192 MiB/tệp/640 MiB ở các ghi chú cũ phản ánh phiên bản code tại thời điểm đó, không còn khớp source hiện tại. Mặc định source hiện tại: tối đa 64 bảng, 10 GiB/tệp, 50 GiB tổng; ZIP vẫn yêu cầu bảng ở gốc, tên hợp lệ và không trùng. Đây là giới hạn code, chưa xác minh giới hạn thực tế của revision Cloud Run đang chạy, request/proxy, bucket và filesystem tạm. Xem [luồng xử lý dữ liệu đầu vào](luồng%20xử%20lý%20dữ%20liệu%20đầu%20vào.md) để biết đầy đủ điều kiện định dạng.
- Cách unblock nhanh không cần sửa code: giải nén ZIP trên máy, chọn các file bảng thực tế rồi tạo ZIP mới sao cho các file nằm trực tiếp ở gốc ZIP; hoặc tải trực tiếp các file bảng. Đảm bảo tên duy nhất, đúng định dạng hỗ trợ, giới hạn dung lượng. Không chạy lại job với cùng ZIP cho tới khi đã kiểm tra cấu trúc.
- Sau khi chuẩn bị bộ dữ liệu thử phù hợp và được nhóm cho phép dùng, tạo một version mới/luồng upload mới để kiểm tra upload → profiling → score; nếu vẫn thất bại thì lấy execution/log mới. Không được kết luận worker ổn chỉ vì execution cũ có lỗi đầu vào đã sửa.
- Chưa xác minh cấu hình chi tiết service/job, executions, bucket, Firestore, Artifact Registry, IAP/IAM và việc image đang chạy có khớp mã nguồn local hay không.
- Việc cần làm tiếp: mở job executions và logs, ghi lỗi thực tế; sau đó hoàn tất các bước 2 và 4. Chỉ khi đã có lỗi và cấu hình được ghi nhận thì nhóm mới lên phương án sửa/triển khai.

### Khái niệm ngắn gọn

- **Cloud Run service**: tiến trình web chạy liên tục/nhận HTTP request; trong dự án này phục vụ giao diện và API.
- **Cloud Run Job**: chương trình chạy theo đợt rồi kết thúc; trong dự án này worker nhận việc profiling/chấm điểm.
- **Bucket (Cloud Storage)**: kho chứa file gốc, profile và báo cáo.
- **Firestore**: cơ sở dữ liệu lưu trạng thái phiên bản, manifest và lịch sử.
- **Artifact Registry**: nơi lưu container image mà service/job khởi chạy.
- **Region**: vị trí trung tâm dữ liệu phục vụ tài nguyên; cả service và job quan sát được ở Singapore region `asia-southeast1`.
