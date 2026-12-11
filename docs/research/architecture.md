### 1. Luồng kiến trúc chi tiết

1. **Chụp và gửi ảnh (API Gateway + Lambda + S3)**
    
    Web xin upload từ API Gateway, Lambda tạo presinged URL cho phép 1 ảnh, hạn vài phút. Client dùng link đó PUT ảnh vào S3 (bucket raw-images)
    
2. **Kích hoạt event xử lý ảnh (S3 Event + Event Bridge + Step Functions)**
    
    Có ảnh mới thì S3 bắn event khởi động 1 lần chạy state machine
    
3. **Pipeline nhận diện biển số (Step Functions + các Lambda)**
    - YOLO crop (Lambda container image): tìm và cắt vùng biển số
    - Rekognition DetectText: đọc chữ trên vùng ảnh vừa cắt
    - Normalize (Lambda): bỏ ký tự lạ, gộp thành 1 dòng, kiểm tra định dạng VN
    - Entry/Exit + fee (Lambda + DynamoDB): biển số chưa có phiên mở thì ENTRY, đã có thì EXIT, tính phí và đóng phiên
4. **Xử lý lỗi (Retry / Catch + SQS DLQ + SNS)**
    
    Bước lỗi thử lại vài lần, vẫn lỗi thì vào DLQ chờ xử lý tay và SNS gửi mail báo cho admin
    
5. **Lưu và phân tích (S3 Events + Glue Catalog + Athena)**
    
    Mỗi lượt vào ra ghi một bản JSON vào S3, Athena chạy SQL trên đó thống kê lưu lượng và doanh thu
    
6. **Hiển thị thông tin (S3 static web + API Gateway + Lambda)**
    
    Dashboard web thấy dữ liệu qua API: các phiên đang gửi, lịch sử, thống kê
    
7. **Giám sát traffic (CloudWatch logs, metrics, dashboard + Alarm + SNS)**
    
    Theo dõi lưu lượng ra vào, tỉ lệ lỗi Rekognition, số lần tính phí thất bại. Cảnh báo nếu vượt ngưỡng
    
8. **Nền tảng (SAM / Cloud Formation, LabRole, Tags, DynamoDB PITR)**
    
    Toàn bộ hạ tầng dựng bằng code, gắn tag `Project / Owner`, bật sao lưu PITR