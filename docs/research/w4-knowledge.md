## <u>IV. Tuần 4</u>

### 1. Công việc và trạng thái

|Bước|Việc|Trạng thái|
|-|-|-|
|1|Throttling cho HTTP API|Xong|
|2|Bucket chỉ nhận HTTPS|Chưa làm|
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
* Khi load test phải tạm nâng mức giới hạn, nếu không phần lớn request sẽ nhận `429`

**Giới hạn Lambda của tài khoản Lab**

* Tối đa 400 Lambda chạy cùng lúc trong `us-east-1`
* Với mỗi ảnh, `pipeline-v1` chạy và chờ Lambda con, tức chiếm 2 suất. 500 ảnh cùng lúc có thể cần tới 1000 suất
* Step Functions không cần Lambda đứng chờ, sẽ so sánh hai thiết kế ở phần load test

### 3. Minh chứng (`docs/evidence/week4/`)

|Ảnh|Nội dung|
|-|-|
|01|Cấu hình throttling trên stage `$default`|
|02|Kết quả 60 request trước và sau khi bật throttling|
