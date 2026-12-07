# Enterprise Data Trust Scoring

Data Trust Workspace là bản dùng chung để tải dataset, trích xuất metadata, bổ sung bằng chứng và chấm điểm độ tin cậy theo phiên bản.

## Chạy local

Mở Docker Desktop, rồi chạy từ thư mục gốc của repo:

```powershell
docker compose -f trust_workspace/compose.yaml up --build -d
```

Mở [http://localhost:8080](http://localhost:8080).

## Tài liệu

- [Data Trust Workspace](trust_workspace/README.md) hướng dẫn sử dụng, đọc điểm, kiểm thử và triển khai lên Google Cloud.
- [Đặc tả hệ thống](dac-ta-data-trust-scoring.md) ghi lại thiết kế ban đầu.
