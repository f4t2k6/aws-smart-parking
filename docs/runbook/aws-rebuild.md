# Dựng lại toàn bộ hệ thống trên AWS

Dùng khi tài khoản Learner Lab bị mất hoặc đổi sang tài khoản mới. Danh sách này lấy từ code trong repo, ảnh minh chứng tuần 1 đến 4 và các lệnh đã chạy.

- Phần A: làm lại theo thứ tự nào
- Phần B: toàn bộ cấu hình cũ, và bản dựng lại khác gì
- Phần C: những phần chưa làm trên AWS

Lệnh viết cho CMD, chạy tại thư mục gốc của repo. Thay `<ACCOUNT_ID>` bằng Account ID 12 số của tài khoản mới.

## A. Các bước dựng lại

### A0. Quy định phải nhớ trước khi chạy

- Lab cho tối đa **10 Lambda chạy cùng lúc** trong cả tài khoản. Vượt có thể bị khoá tài khoản và xoá hết resource
- Không chạy `scripts/test_throttling.py` và load test cho đến khi có bước kiểm tra trần ở A5
- Chỉ dùng `us-east-1`. Không tạo IAM role, luôn dùng `LabRole`

### A1. Nối máy với tài khoản mới

1. Start Lab, chờ đèn xanh. AWS Details → Show → copy đoạn credentials
2. Chạy:

```
uv run python scripts\update_credentials.py
aws configure set region us-east-1
aws sts get-caller-identity --query Account
```

- Dòng cuối in ra Account ID mới
- `update_credentials.py` sẽ báo lỗi `NoSuchBucket` hoặc `AccessDenied` vì bucket chưa có. Ở bước này lỗi đó là bình thường, credentials đã được lưu

### A2. Xem tài khoản còn gì

```
aws s3 ls
aws lambda list-functions --query "Functions[].FunctionName"
aws dynamodb list-tables
aws apigatewayv2 get-apis --query "Items[].Name"
aws ecr describe-repositories --query "repositories[].repositoryName"
```

- **Còn đủ** `smart-parking-24110118-use1`, 5 Lambda, `ParkingSessions`, `smart-parking-api`, `plate-detect`: không dựng lại. Chỉ đặt trần cho từng Lambda (phần B3) rồi triển khai `infra/template.yaml`
- **Không còn gì**: làm tiếp A3
- **Còn một phần**: dừng lại. Stack ở A4 sẽ lỗi nếu trùng tên với resource đang có

Lab có sẵn 2 Lambda của riêng nó, đó không phải của project.

### A3. Kiểm tra LabRole và đẩy image lên ECR

```
aws iam get-role --role-name LabRole --query Role.AssumeRolePolicyDocument.Statement[].Principal
```

Phải có `lambda.amazonaws.com`, `states.amazonaws.com`, `events.amazonaws.com`. Thiếu một trong ba thì dừng lại.

Mở Docker Desktop rồi chạy:

```
aws ecr create-repository --repository-name plate-detect --image-scanning-configuration scanOnPush=true --tags Key=Project,Value=smart-parking Key=Owner,Value=24110118 Key=Environment,Value=dev
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com
docker build --platform linux/amd64 --provenance=false -t <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/plate-detect:v2 src\lambdas\plate_detect
docker push <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/plate-detect:v2
```

Image phải có trước, vì Lambda `plate-detect` được tạo từ image này. `--provenance=false` là bắt buộc, thiếu nó Lambda có thể không nhận image.

### A4. Tạo toàn bộ phần còn lại bằng một lệnh

```
cd infra\full-stack
sam validate --lint
sam deploy --image-repository <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/plate-detect
cd ..\..
```

- SAM liệt kê **13 resource**, tất cả đều là `+ Add`, và không có dòng nào là `AWS::IAM::Role`. Đúng thì gõ `y`
- SAM tự tạo thêm một bucket `aws-sam-cli-managed-default-...` để chứa file triển khai. Nhớ xoá bucket này lúc dọn tài nguyên

Nếu lỗi:

| Báo lỗi | Cách xử lý |
|-|-|
| `BucketAlreadyExists` | Tên bucket là duy nhất toàn cầu, tài khoản cũ có thể còn giữ tên. Thêm `--parameter-overrides BucketName=smart-parking-24110118-use1-v2` vào lệnh deploy, rồi đổi tên bucket ở các file trong phần B9 |
| Lỗi ở `ReservedConcurrentExecutions` | Lab không cho đặt trần. Dừng lại, không được test đồng thời |
| Không assume được `LabRole` | Xem lại kết quả A3 |
| Stack ở trạng thái `ROLLBACK_COMPLETE` | Chạy `aws cloudformation delete-stack --stack-name smart-parking`, sửa nguyên nhân rồi deploy lại |

### A5. Kiểm tra

Trần của từng Lambda, phải lần lượt là 2, 2, 2, 1:

```
aws lambda get-function-concurrency --function-name get-upload-url
aws lambda get-function-concurrency --function-name plate-detect
aws lambda get-function-concurrency --function-name read-text
aws lambda get-function-concurrency --function-name process-entry-exit
```

Chạy thử một xe vào rồi ra, chờ lệnh đầu có kết quả rồi mới chạy lệnh sau:

```
uv run python scripts\send_photo.py in data\raw\img_01.jpg
uv run python scripts\send_photo.py out data\raw\img_01.jpg
```

Đúng thì lần đầu ra `ENTRY`, lần sau ra `EXIT` với phí 5.000đ. Lần gọi đầu có thể mất thêm khoảng 10 giây do cold start.

Xem nhanh trên Console:

- [ ] S3: Versioning bật, Block Public Access bật, bucket policy `DenyInsecureTransport`, EventBridge bật, đủ 3 tag
- [ ] DynamoDB: `ParkingSessions` On-demand, PITR bật 35 ngày
- [ ] API Gateway: route `POST /upload-url`, CORS, throttling 5/giây và burst 2
- [ ] Lambda: 4 hàm, role `LabRole`
- [ ] Step Functions: `parking-pipeline` có 2 lần chạy `Succeeded`
- [ ] SQS: `recognition-dlq` không có message
- [ ] EventBridge: rule `parking-photo-uploaded` ở trạng thái Enabled

## B. Toàn bộ cấu hình

Cột "Cũ" là cấu hình trên tài khoản đã bị khoá. Cột "Dựng lại" là giá trị trong `infra/full-stack/template.yaml`.

### B0. Chung

| Mục | Giá trị |
|-|-|
| Region | `us-east-1` |
| Role cho mọi dịch vụ | `LabRole` |
| Tag | `Project=smart-parking`, `Owner=24110118`, `Environment=dev` |
| Mạng | Không tạo VPC riêng |

### B1. S3

| Mục | Cũ | Dựng lại |
|-|-|-|
| Tên bucket | `smart-parking-24110118-use1` | Giữ nguyên |
| Block all public access | Bật | Giữ nguyên |
| Mã hoá | SSE-S3 (AES256) | Giữ nguyên |
| Versioning | Bật | Giữ nguyên |
| Bucket policy | `DenyInsecureTransport`, chỉ nhận HTTPS | Giữ nguyên |
| Khi có ảnh mới | Gọi thẳng Lambda `pipeline-v1`, lọc prefix `raw-images/` | Gửi sự kiện sang EventBridge |
| CORS | Chưa có | Cho phép `PUT` với header `content-type`, để trang web upload được ảnh |

Prefix đã dùng:

| Prefix | Nội dung |
|-|-|
| `raw-images/{in,out}/YYYY/MM/DD/` | Ảnh gốc |
| `crops/{in,out}/YYYY/MM/DD/` | Ảnh biển số đã cắt |
| `events/dt=YYYY-MM-DD/` | Sự kiện vào/ra dạng JSON |
| `athena-results/` | Kết quả truy vấn Athena |

Không cần tạo folder bằng tay, S3 tự có prefix khi có file.

### B2. DynamoDB

| Mục | Giá trị (giữ nguyên) |
|-|-|
| Tên bảng | `ParkingSessions` |
| Partition key | `plate` (String) |
| Sort key | `entryTime` (String) |
| Capacity | On-demand |
| Table class | Standard |
| Index phụ | Không |
| Mã hoá | Owned by Amazon DynamoDB (mặc định) |
| Deletion protection | Tắt |
| PITR | Bật, 35 ngày |

### B3. Lambda

Tất cả chạy x86_64, role `LabRole`.

| Hàm | Runtime | RAM | Timeout | Handler | Trần chạy cùng lúc |
|-|-|-|-|-|-|
| `get-upload-url` | Cũ: Python 3.15. Dựng lại: 3.14 | 128 MB | 10s | `app.lambda_handler` | 2 |
| `plate-detect` | Container (Python 3.14) | 2048 MB | 60s | Trong Dockerfile | 2 |
| `read-text` | Python 3.14 | 256 MB | 30s | `app.lambda_handler` | 2 |
| `process-entry-exit` | Python 3.14 | 256 MB | 30s | `app.lambda_handler` | 1 |
| `pipeline-v1` (chỉ bản cũ) | Python 3.14 | 256 MB | 150s | `app.lambda_handler` | Phần B8 |

- Bản cũ không hàm nào có trần. Tổng trần mới là 7, chừa chỗ cho hàm thống kê của trang web
- `get-upload-url` cũ được tạo trên Console bằng cách dán code. RAM và timeout của bản cũ không được ghi lại, nên 128 MB và 10s là giá trị chọn mới
- Đặt trần bằng tay: `aws lambda put-function-concurrency --function-name <TÊN> --reserved-concurrent-executions <SỐ>`

Biến môi trường:

| Hàm | Biến |
|-|-|
| `get-upload-url` | `BUCKET_NAME=smart-parking-24110118-use1`, `UPLOAD_PREFIX=raw-images/`, `URL_EXPIRES=300` |
| `process-entry-exit` | `TABLE_NAME=ParkingSessions`, `FIRST_BLOCK_HOURS=2`, `FIRST_BLOCK_FEE=5000`, `HOURLY_FEE=2000`, `DAILY_CAP=30000` |
| `plate-detect` | Không đặt. Mặc định trong code: `MIN_CONFIDENCE=0.1` |
| `read-text` | Không có |
| `pipeline-v1` | Không đặt. Mặc định trong code: `STEPS=plate-detect,read-text,process-entry-exit` |

### B4. ECR

| Mục | Giá trị |
|-|-|
| Repository | `plate-detect` |
| Scan on push | Bật |
| Tag đang dùng | `v2` (đặt biển số giữa nền xám). `v1` là bản cắt sát, không cần đẩy lại |
| Thư viện | `numpy 2.5.5`, `onnxruntime 1.32.0`, `pillow 13.0.0` |
| Model | `src/lambdas/plate_detect/model/best.onnx` (có trong repo) |

### B5. API Gateway

| Mục | Cũ | Dựng lại |
|-|-|-|
| Loại và tên | HTTP API `smart-parking-api` | Giữ nguyên |
| Route | `POST /upload-url` → `get-upload-url`, payload 2.0 | Giữ nguyên |
| Stage | `$default`, auto-deploy bật | Giữ nguyên |
| CORS | Origin `*`, method `POST, OPTIONS`, header `content-type` | Giữ nguyên |
| Throttling | Rate 5, burst 10 | Rate 5, **burst 2** vì burst 10 quá sát giới hạn của Lab |
| URL | Mất theo tài khoản cũ | URL mới. `send_photo.py` tự tìm theo tên API nên không phải sửa |

### B6. Step Functions, SQS, EventBridge

Phần này mới, chưa từng chạy trên AWS. Đã chạy đúng 5 tình huống trên bản giả lập Step Functions.

| Resource | Cấu hình |
|-|-|
| State machine `parking-pipeline` | Standard, định nghĩa ở `infra/parking_pipeline.asl.json` |
| Retry | Quá tải: tối đa 6 lần. Lỗi khác: tối đa 2 lần. Sau đó vào DLQ |
| Queue `recognition-dlq` | Giữ message 14 ngày, mã hoá SSE-SQS |
| Rule `parking-photo-uploaded` | Sự kiện `Object Created` của bucket, prefix `raw-images/`, gửi `{bucket, key}` |

### B7. Rekognition

Không phải tạo gì. `read-text` gọi `DetectText` trên ảnh trong `crops/`.

### B8. `pipeline-v1` (không dựng lại mặc định)

Step Functions thay cho hàm này. Số đo của v1 đã có trong minh chứng tuần 3. Chỉ dựng lại nếu cần đo thêm để so sánh, **và chỉ sau khi A5 đạt**:

```
uv run python -m zipfile -c build\pipeline_v1.zip src\lambdas\pipeline_v1\app.py
aws lambda create-function --function-name pipeline-v1 --runtime python3.14 --handler app.lambda_handler --role arn:aws:iam::<ACCOUNT_ID>:role/LabRole --zip-file fileb://build/pipeline_v1.zip --memory-size 256 --timeout 150 --tags "Project=smart-parking,Owner=24110118,Environment=dev"
aws lambda put-function-concurrency --function-name pipeline-v1 --reserved-concurrent-executions 1
aws lambda add-permission --function-name pipeline-v1 --statement-id s3-raw-images --action lambda:InvokeFunction --principal s3.amazonaws.com --source-arn arn:aws:s3:::smart-parking-24110118-use1 --source-account <ACCOUNT_ID>
```

Sau đó sửa Account ID trong `infra/s3-notification.json` rồi gắn vào bucket. Lệnh gắn **ghi đè** cấu hình EventBridge nên v2 sẽ ngừng chạy:

```
aws s3api put-bucket-notification-configuration --bucket smart-parking-24110118-use1 --notification-configuration file://infra/s3-notification.json
```

Trả lại v2:

```
aws s3api put-bucket-notification-configuration --bucket smart-parking-24110118-use1 --notification-configuration file://infra/s3-notification-v2.json
```

### B9. File phải sửa khi đổi tài khoản hoặc tên bucket

| Khi | File |
|-|-|
| Đổi Account ID | `infra/s3-notification.json` (chỉ khi dùng `pipeline-v1`) |
| Đổi tên bucket | `scripts/send_photo.py`, `scripts/update_credentials.py`, `tests/events/*.json`, `infra/s3-https-only-policy.json`, `infra/template.yaml`, `infra/samconfig.toml` |

### B10. Dữ liệu

| Dữ liệu | Tình trạng |
|-|-|
| 18 ảnh gốc và `ground_truth.csv` | Còn trên máy, trong `data/raw/` |
| Code, model, cấu hình | Còn trên máy. Cần commit các file mới của tuần 4 |
| Phiên gửi xe, file sự kiện, ảnh đã upload, log CloudWatch | Mất nếu tài khoản bị xoá. Đều là dữ liệu test, tạo lại bằng `send_photo.py` |
| Ảnh minh chứng tuần 1 đến 4 | Còn trong `docs/evidence/` |

## C. Chưa làm trên AWS

Các phần này chưa từng có nên không nằm trong danh sách dựng lại, sẽ thêm vào template khi làm tới:

- CloudWatch dashboard và cảnh báo SNS
- Glue Data Catalog và Athena
- Bucket riêng cho trang web tĩnh
- Lambda và route cho trang web đọc thống kê
