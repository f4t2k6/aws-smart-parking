## <u>IV. Tuần 4</u>

### 1. Công việc và trạng thái

|Bước|Việc|Trạng thái|
|-|-|-|
|1|Throttling cho HTTP API|Xong|
|2|Bucket chỉ nhận HTTPS|Xong|
|3|SAM template: Step Functions, retry có giới hạn, SQS DLQ|Xong, đã chạy trên AWS một lượt vào và ra|
|4|CloudWatch dashboard + cảnh báo SNS|Chưa làm|
|5|Athena thống kê theo giờ|Đã viết, chưa bật được vì AWS từ chối Glue trên tài khoản mới. Tạm đếm từ file trong `events/`|
|6|Trang web tĩnh trên S3|Xong, đã chạy một lượt vào và ra trên web|
|7|Dựng lại hệ thống trên tài khoản AWS cá nhân|Xong phần đã có ở Learner Lab, 19 tài nguyên. Sau bước 6 là 26|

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

### 4. Pipeline v2: Step Functions và DLQ

**Vì sao cần**

* `pipeline-v1` là Lambda đứng chờ 3 Lambda khác, nên mỗi ảnh chiếm 2 Lambda cùng lúc
* Ảnh lỗi ở v1 không được giữ lại để xử lý lại

**Cách hoạt động** (`infra/parking_pipeline.asl.json`)

* Step Functions gọi lần lượt `plate-detect`, `read-text`, `process-entry-exit`, không có Lambda nào phải chờ
* Lỗi quá tải: retry tối đa 6 lần, thời gian chờ tăng dần. Jitter làm thời gian chờ ngẫu nhiên để các ảnh không thử lại cùng lúc
* Lỗi khác: retry tối đa 2 lần. Hết lượt thì gửi vào `recognition-dlq`
* Không đọc được biển số: không retry vì cùng một ảnh cho cùng kết quả, gửi thẳng vào DLQ
* Bước cuối ghi kết quả vào `results/<tên ảnh>.json`, kể cả khi không đọc được biển số hoặc xử lý lỗi. Step Functions gọi thẳng S3 nên không cần thêm Lambda

**Kiểm tra**

* `tests/stepfunctions/run_local.py` chạy state machine trên Step Functions Local. Lambda và SQS được giả lập, nên test này kiểm tra luồng xử lý, không kiểm tra quyền và Lambda thật

### 5. Trang web tĩnh

* `web/` là HTML/CSS/JavaScript thuần, không cần build nên đưa thẳng lên S3 được
* `API_BASE` trong `config.js` để trống thì dùng dữ liệu giả, điền URL thì gọi API thật
* Ảnh được trình duyệt gửi thẳng lên S3 bằng presigned URL, nên bucket cần CORS cho phép `PUT`
* `tests/web/check_web.mjs` mở trang bằng Playwright và chạy 31 kiểm tra

**Lambda `query-api`** (`src/lambdas/query_api/app.py`)

|Route|Nguồn dữ liệu|Kết quả|
|-|-|-|
|`GET /result`|`results/` trên S3|Kết quả của ảnh vừa gửi, hoặc `PENDING` nếu chưa xử lý xong|
|`GET /sessions`|DynamoDB|50 phiên mới nhất, 3 ký tự cuối của biển số được che|
|`GET /stats`|`events/` trên S3 và DynamoDB|Lượt vào, lượt ra, doanh thu theo giờ và số xe trong bãi|

* Pipeline chạy bất đồng bộ nên `POST /upload-url` không trả được kết quả nhận diện. Trang web hỏi lại `GET /result` nhiều lần đến khi có kết quả

**Mã truy cập**

* Mỗi request gửi mã trong header `x-access-code`. Sai hoặc thiếu thì Lambda trả `401`, nên không xin được link upload và không tốn phí Rekognition
* So sánh bằng `hmac.compare_digest`: thời gian so sánh không phụ thuộc số ký tự đúng, nên không đoán dần mã được qua thời gian phản hồi
* Mã nằm trong tham số `NoEcho` của template, không nằm trong repo
* Giới hạn: mọi người dùng chung một mã, và request sai mã vẫn chiếm throttling của API

**Đưa lên S3** (`scripts/deploy_web.py`)

* Web nằm ở bucket riêng cho phép đọc công khai. Bucket chứa ảnh xe vẫn chặn truy cập công khai
* Dùng endpoint `https://<bucket>.s3.<region>.amazonaws.com/index.html` vì website endpoint của S3 chỉ có HTTP
* Script tạo `config.js` có URL của API lúc upload, nên URL không nằm trong repo. Ai mở trang vẫn xem được URL này

**Thống kê khi chưa có Athena**

* Lệnh tạo Glue database trả về `AccessDeniedException` với nội dung trống, cả từ CloudFormation lẫn AWS CLI. Nhiều khả năng AWS chưa mở Glue cho tài khoản mới, đã gửi support case ngày 02/01
* CloudFormation tự hoàn tác cả lần deploy khi một tài nguyên lỗi, hệ thống đang chạy không bị ảnh hưởng
* Tham số `UseAthena=false` bỏ qua Glue và Athena. `query-api` đọc từng file của ngày cần xem trong `events/`, mỗi file một request, nên chỉ hợp khi ít xe
* Khi dùng được Glue thì deploy lại với `UseAthena=true`

### 6. Chi phí v1 và v2

Ước tính cho 1.000 ảnh, đơn giá `us-east-1` ngày 02/01/2027, chưa trừ free tier:

|Thành phần|v1|v2|
|-|-|-|
|Rekognition|$1.000|$1.000|
|`plate-detect` warm: 2 GB × 0,376 giây|$0.013|$0.013|
|Điều phối|$0.021: 0,25 GB × khoảng 5 giây|$0.150: 6 state transition|
|Ghi kết quả vào S3|không có|$0.005|
|Tổng|$1.03|$1.17|

* Đơn giá: Lambda $0.0000166667 mỗi GB-giây, Step Functions Standard $0.000025 mỗi state transition, Rekognition $0.001 mỗi ảnh, S3 `PUT` $0.005 cho 1.000 request
* 5 giây là thời gian đo từ phía client ở tuần 3, nên chi phí điều phối của v1 chỉ là ước tính
* v2 đắt hơn khoảng 13%, đổi lại có retry, DLQ và lịch sử từng bước

### 7. Tài khoản AWS cá nhân (gói Free)

**Hai loại giới hạn**

* Tiền và thời gian: $100 credit, hết hạn 02/07/2027. Hết một trong hai thì tài khoản bị khoá, dữ liệu bị xoá sau 90 ngày nếu không nâng cấp
* Quota: mức tải tối đa, đặt riêng cho từng tài khoản và từng Region. Ví dụ số Lambda chạy cùng lúc, số lần gọi Rekognition mỗi giây

**Cần nhớ**

* Gói Free không tính phí. Nâng lên gói Paid thì không quay lại Free được
* Tài khoản mới có quota Lambda thấp hơn mặc định 1.000. Vượt quota thì request bị từ chối (`429`)
* Region do AWS gán theo quốc gia, không đổi được trên gói Free
* Xem quota bằng `aws lambda get-account-settings` và `aws service-quotas list-service-quotas`. Hai lệnh này chỉ đọc, không tạo tải
* Quota đo được ở `ap-south-1`: 10 Lambda chạy cùng lúc, Rekognition `DetectText` 5 lần/giây
* Với quota 10 thì không đặt được reserved concurrency, vì AWS bắt buộc chừa lại một phần quota chung. Load test phải đi qua SQS và giới hạn tốc độ ở đó

**Lần chạy đầu trên AWS**

* Xe vào mất 16,0 giây trong Step Functions, xe ra mất 1,4 giây. Phần chênh lệch là cold start: Lambda phải tải image và nạp model ở lần gọi đầu
* Cuối buổi chạy `aws events disable-rule --name parking-photo-uploaded`. Khi rule tắt, ảnh gửi lên không kích hoạt pipeline nên không tốn phí Rekognition

### 8. Minh chứng (`docs/evidence/week4/`)

|Ảnh|Nội dung|
|-|-|
|01|Cấu hình throttling trên stage `$default`|
|03|Bucket policy chỉ nhận HTTPS|
|04|Cùng một lệnh: HTTP bị từ chối, HTTPS chạy được|
|05|Kết quả test 5 tình huống trên Step Functions Local|
|06|Kết quả 31 kiểm tra trang web|
|07, 08|Giao diện web trên máy tính và điện thoại, dữ liệu giả|
|09|Gói Free của tài khoản cá nhân: còn $100 credit, hết hạn 02/07/2027|
|10|Quota của tài khoản cá nhân|
|11|Repository `plate-detect` trên ECR|
|12|19 tài nguyên của stack `smart-parking`, đã che ID của API|
|13|Sơ đồ một lần chạy `parking-pipeline` thành công|
|14|Kết quả lượt vào và ra đầu tiên|
|15|Trang web trên S3 sau một lượt vào và ra, đã che biển số|
