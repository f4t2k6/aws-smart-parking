### 1\. Các dịch vụ bắt buộc dùng + Kiến thức

Rekognition: dịch vụ Amazon nhận diện chữ trong ảnh thành text

S3: Simple Storage Service lưu trữ object storage

Lambda: dịch vụ serverless theo FaaS (function as a service), chạy source code không cần máy chủ - backend web, xử lý data…

DynamoDB: dịch vụ database NoSQL serverless, mô hình data \[key - value] và document

Athena: truy vấn dữ liệu serverless, chạy query SQL trên data lưu trữ trong S3

API Gateway: cửa trước tiếp nhận request đến các service backend ở trên, xác thực phân quyền, kiểm soát lưu lượng

\---

Glue Data Catalog: lưu schema (tên bảng, các cột, data type và data nằm ở đâu trong S3), vì S3 chỉ lưu ở định dạng JSON, nó giúp Athena đọc được và chạy query SQL

AWS CloudFormation: dịch vụ IaC (Infrastructure as Code), khai báo tài nguyên EC2, IAM… trong .ymal rồi nó tự tạo / cập nhật / xóa

AWS SAM: serverless application model - mở rộng của CloudFormation chuyên cho ứng dụng serverless (Lambda, API Gateway, DynamoDB)

LabRole: IAM Role tạo sẵn trong Learner Lab, gán quyền cho các service như EC2 / Lambda khi thực hành

Tags: các cặp \[key - value] gắn lên tài nguyên (S3, EC2, Lambda…) để phân loại quản lý, theo dõi chi phí và phân quyền

***Yêu cầu nâng cao***

* CloudWatch Dashboard: bảng điều khiển theo dõi metrics, alarms và data trên 1 màn hình theo real time. Giám sát lưu lượng ra vào, tỉ lệ lỗi Rekognition \& tính phí, cảnh báo SNS (Simple Notification Service) khi vượt ngưỡng
* DLQ (Dead-Letter Queue) trong Amazon SQS: queue phụ chứa các messages không thành công sau n lần thử lại (thông qua `maxReceiveCount`). Dùng cho ảnh nhận diện lỗi
* DynamoDB PITR \& Runbook: tính năng sao lưu, khôi phục table data bất kỳ thời điểm giây nào trong 35 ngày gần nhất - tài liệu quy định quy trình ứng phó khôi phục sự cố \[Chỉ số mục tiêu RTO và RPO - Các bước thực thi - Quy trình kiểm tra]
* Load test: 500 lượt gửi đồng thời (dùng k6 / Locust / Artillery), báo cáo latency p95/p99, tỉ lệ thành công và chi phí mỗi ảnh
* Step Functions: viết lại pipeline thành state machine có xử lý lỗi và phân tích chi phí so với design Lambda thuần ban đầu

### 2\. Luồng xử lý dữ liệu

API Gateway + Lambada cấp presigned URL, client upload ảnh lên S3

YOLO cắt vùng biển số, Lambda gọi Rekognition DetectText nhận diện và chuẩn hóa biển số (bỏ ký tự lạ, gộp 2 dòng biển số, kiểm tra định dạng biển số VN)

Lưu phiên gửi xe vào DynamoDB

Athena phân tích dữ liệu lịch sử, sau đó thống kế lưu lượng giờ và tính phí

