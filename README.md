# Data Trust Workspace

Đây là ứng dụng duy nhất nhóm dùng để phát triển và demo **Enterprise Data Trust Scoring**. Luồng sản phẩm là `trust_workspace/`: giao diện upload → API → worker profiling → rules-based scoring → lịch sử và report. Mã Portal cũ (React/FastAPI/Streamlit/Spark) đã được gỡ khỏi nhánh làm việc này.

> Stack Docker cũ `bigdata_trust_score` trên máy phát triển đã được dừng. Container web cũ và PostgreSQL không bị xóa; image/volume được giữ lại để bảo toàn lịch sử. Stack `data-trust-workspace` là stack mới và đang chạy riêng. Không thay đổi project Google Cloud trong bước dọn luồng local này.

## Chạy local trên Windows

1. Cài và mở Docker Desktop.
2. Từ thư mục gốc repo, chạy:

   ```powershell
   .\start.ps1
   ```

3. Mở [http://localhost:8080](http://localhost:8080).
4. Dừng ứng dụng, giữ dữ liệu local:

   ```powershell
   docker compose -f trust_workspace/compose.yaml down
   ```

Dữ liệu trạng thái local nằm trong volume Docker riêng. Lệnh `down` không xóa volume. Không dùng `docker compose down -v` nếu muốn giữ các phiên bản đã upload.

## Cấu trúc chính

- `trust_workspace/static/`: giao diện trình duyệt.
- `trust_workspace/server.py`: HTTP API.
- `trust_workspace/workflow.py`: điều phối upload, profile, scoring và lịch sử.
- `trust_workspace/worker.py`: worker tách riêng để xử lý nền.
- `trust_workspace/profiling.py`, `formats.py`, `sources.py`: đọc dữ liệu, profiling và đối chiếu nguồn.
- `trust_workspace/model.py`: chín tiêu chí và rule-based score.
- `trust_workspace/storage.py`: SQLite/local blobs hoặc Firestore/Cloud Storage trên GCP.
- `trust_workspace/compose.yaml`: web và worker chạy local.
- `trust_workspace/deploy.sh`: script triển khai GCP; script này thay đổi tài nguyên cloud, không dùng để kiểm tra cấu hình.

## Tài liệu nhóm

- [README vận hành Workspace](trust_workspace/README.md)
- [Sơ đồ luồng kiến trúc](docs/s%C6%A1%20%C4%91%E1%BB%93%20lu%E1%BB%93ng%20ki%E1%BA%BFn%20tr%C3%BAc%20d%E1%BB%B1%20%C3%A1n.md)
- [Task list hoàn thiện](docs/task%20list.md)
- [Kiểm kê Google Cloud](docs/L%E1%BA%A5y%20c%E1%BA%A5u%20h%C3%ACnh%20tri%E1%BB%83n%20khai%20Google%20Cloud.md)
- [Đặc tả/tiêu chí môn học](dac-ta-data-trust-scoring.md)

Workspace hiện dùng rule-based scoring. Profile y tế, tài chính/ngân hàng và thương mại/bán lẻ là baseline đề xuất, không phải trọng số do quy định ngành ban hành; các domain khác giữ trọng số hiện tại và domain Khác yêu cầu mô tả. Xem [giải thích domain và trọng số](docs/domain%20profiles%20and%20weights.md) và README Workspace trước khi diễn giải điểm.
