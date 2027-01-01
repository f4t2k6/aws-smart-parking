## <u>IV. Tuần 4</u>

### 1. Công việc và trạng thái

|Bước|Việc|Trạng thái|
|-|-|-|
|1|Throttling cho HTTP API|Xong|
|2|Bucket chỉ nhận HTTPS|Xong|
|3|SAM template: Step Functions, retry có giới hạn, SQS DLQ|Chưa làm|
|4|CloudWatch dashboard + cảnh báo SNS|Chưa làm|
|5|Athena thống kê theo giờ|Chưa làm|
|6|Trang web tĩnh trên S3|Chưa làm|

Bước 4 làm sau bước 3 vì dashboard và cảnh báo phải theo dõi cả state machine và DLQ.

### 2. Throttling cho HTTP API

**Vì sao cần**

* `POST /upload-url` là API công khai. Ai có URL cũng gọi được liên tục
* Mỗi lần gọi chạy một Lambda. Mỗi link xin được cho phép upload một ảnh, kéo theo cả pipeline và phí Rekognition

**Cách hoạt động**

* API Gateway dùng thuật toán token bucket, mỗi request tiêu một token
* Rate = 5: mỗi giây nạp lại 5 token, tương đương 300 xe/phút
* Burst = 10: chứa tối đa 10 token, nên khoảng 10 request đến cùng lúc vẫn được nhận
* Hết token thì API Gateway trả `429 Too Many Requests` và không gọi Lambda
* AWS ghi rõ đây là mức mục tiêu, không phải giới hạn tuyệt đối

**Kiểm tra** (`scripts/test_throttling.py`, 60 request cùng lúc)

|Thời điểm|200|429|Request gửi sau 3 giây|
|-|-|-|-|
|Trước khi bật|60|0|200|
|Sau khi bật|23|37|200|

* Lần chạy sau khi bật kéo dài 3,9 giây. Số request tối đa được nhận khoảng 10 + 5 × 3,9 ≈ 29, kết quả 23 nằm trong mức này
* Load test 500 lượt phải thiết kế lại để số Lambda chạy cùng lúc không vượt giới hạn của Lab

**Giới hạn Lambda của Learner Lab**

* README của Lab: tối đa 10 Lambda chạy cùng lúc trong cả tài khoản. Vượt giới hạn có thể bị khoá tài khoản và xoá toàn bộ resource
* `aws lambda get-account-settings` trả về 400. Đây là giới hạn của AWS, không phải giới hạn của Lab
* Bài test 60 request cùng lúc chạy khi chưa có throttling nên nhiều khả năng đã vượt 10. Tài khoản bị khoá lúc 13:27 ngày 01/01
* Không chạy lại `test_throttling.py` với số request này. Trước khi test đồng thời phải đặt giới hạn số bản chạy cho từng Lambda

### 3. Bucket chỉ nhận HTTPS

**Vì sao cần**

* S3 nhận cả HTTP lẫn HTTPS. Nếu client dùng HTTP, ảnh biển số đi qua mạng mà không được mã hoá

**Cách hoạt động** (`infra/s3-https-only-policy.json`)

* Với mỗi request, S3 đặt `aws:SecureTransport` là `true` nếu đi qua HTTPS và `false` nếu đi qua HTTP
* Policy từ chối (`Deny`) mọi thao tác khi giá trị là `false`
* Trong IAM, `Deny` luôn thắng `Allow`, nên tài khoản có đủ quyền vẫn bị chặn nếu dùng HTTP
* `Resource` có hai dòng vì thao tác trên bucket và trên object dùng hai ARN khác nhau
* Pipeline không bị ảnh hưởng vì boto3 và presigned URL đều dùng HTTPS

**Kiểm tra**

|Lệnh `aws s3 ls` trên `events/`|Kết quả|
|-|-|
|Qua HTTP (`--endpoint-url http://...`)|`AccessDenied`, explicit deny in a resource-based policy|
|Qua HTTPS (mặc định)|Liệt kê được các thư mục `dt=...`|

* Phải kiểm tra bằng request đã ký (AWS CLI). Mở link bằng trình duyệt luôn nhận `403` vì bucket đã chặn truy cập công khai, nên không chứng minh được policy có tác dụng

### 4. Minh chứng (`docs/evidence/week4/`)

|Ảnh|Nội dung|
|-|-|
|01|Cấu hình throttling trên stage `$default`|
|03|Bucket policy chỉ nhận HTTPS|
|04|Cùng một lệnh: HTTP bị từ chối, HTTPS chạy được|
