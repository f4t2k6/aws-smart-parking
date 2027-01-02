# Dựng lại toàn bộ hệ thống trên AWS

Dùng khi chuyển hệ thống sang tài khoản AWS mới. Danh sách này lấy từ code trong repo, ảnh minh chứng tuần 1 đến 4 và các lệnh đã chạy.

- Phần A: làm lại theo thứ tự nào. Viết cho **tài khoản AWS cá nhân**, khác biệt của Learner Lab ở A6
- Phần B: toàn bộ cấu hình cũ, và bản dựng lại khác gì
- Phần C: những phần chưa làm trên AWS

Lệnh viết cho CMD, chạy tại thư mục gốc của repo. Thay `<ACCOUNT_ID>` bằng Account ID 12 số và `<REGION>` bằng Region của project. Không ghi Account ID vào file trong repo.

## A. Các bước dựng lại

### A0. Quy định phải nhớ trước khi chạy

- Region do AWS chọn theo quốc gia lúc đăng ký và không đổi được. Việt Nam là `ap-south-1` (Mumbai)
- Không dùng root user để chạy lệnh. Không tạo access key dài hạn, chỉ dùng `aws login`
- Không chạy `scripts/test_throttling.py` và load test cho đến khi biết giới hạn số Lambda chạy cùng lúc ở A2
- Gói miễn phí dùng credit, có thời hạn. Kiểm tra credit còn lại trong AWS Settings sau mỗi buổi làm

### A1. Nối máy với tài khoản mới

`aws login` cần AWS CLI từ 2.32.0:

```
aws --version
```

Cất file credentials cũ của Learner Lab, vì AWS CLI ưu tiên file này hơn cấu hình mới. Nếu báo không tìm thấy file thì bỏ qua:

```
ren "%USERPROFILE%\.aws\credentials" credentials.lab-old
```

Đăng nhập. Nếu được hỏi Region thì nhập Region của project:

```
aws login --profile signin
```

Cho profile mặc định lấy credentials từ lần đăng nhập này. Cách này giúp SAM CLI và các script Python dùng được mà không cần cài thêm gì:

```
aws configure set credential_process "aws configure export-credentials --profile signin --format process"
aws configure set region <REGION>
aws sts get-caller-identity --query Account
```

Dòng cuối in ra Account ID. Phiên đăng nhập kéo dài tối đa 12 giờ, hết hạn thì chạy lại `aws login --profile signin`. `update_credentials.py` chỉ dùng cho Learner Lab.

### A2. Kiểm tra tài khoản

```
aws lambda get-account-settings --query AccountLimit
aws s3 ls
aws lambda list-functions --query "Functions[].FunctionName"
```

- `ConcurrentExecutions` là số Lambda được chạy cùng lúc. Tài khoản mới có thể chỉ có 10. Vượt giới hạn thì AWS từ chối request (mã 429)
- Hai lệnh sau phải không có bucket hay Lambda nào trùng tên với project

### A3. Đẩy image lên ECR

Mở Docker Desktop rồi chạy:

```
aws ecr create-repository --repository-name plate-detect --image-scanning-configuration scanOnPush=true --tags Key=Project,Value=smart-parking Key=Owner,Value=24110118 Key=Environment,Value=dev
set DCFG=%TEMP%\docker-ecr
mkdir "%DCFG%"
echo {"auths":{"<ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com":{}}}> "%DCFG%\config.json"
aws ecr get-login-password | docker --config "%DCFG%" login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com
docker build --platform linux/amd64 --provenance=false -t <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/plate-detect:v2 src\lambdas\plate_detect
docker --config "%DCFG%" push <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/plate-detect:v2
rmdir /s /q "%DCFG%"
```

Thư mục `%DCFG%` giữ mật khẩu ECR tạm thời. Không dùng `docker login` thông thường, vì trên Windows lệnh đó báo lỗi `The stub received bad data`.

Image phải có trước, vì Lambda `plate-detect` được tạo từ image này. `--provenance=false` là bắt buộc, thiếu nó Lambda có thể không nhận image.

### A4. Tạo toàn bộ phần còn lại bằng một lệnh

Cài SAM CLI nếu chưa có: `uv tool install --python 3.13 aws-sam-cli`

```
cd infra\full-stack
sam validate --lint
for /f %i in ('python -c "import secrets; print(secrets.token_hex(8))"') do set CODE=%i
sam deploy --image-repository <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/plate-detect --parameter-overrides AccessCode=%CODE%
cd ..\..
```

- SAM liệt kê **26 resource**, tất cả đều là `+ Add`, trong đó có 7 dòng `AWS::IAM::Role`. Đúng thì gõ `y`
- Mặc định `UseAthena=false`: chưa tạo Glue và Athena, thống kê theo giờ được đếm trực tiếp từ các file trong `events/`. Lý do: ngày 02/01/2027 tài khoản mới bị Glue từ chối (`AccessDeniedException` khi tạo database), làm cả lần deploy bị hoàn tác
- Khi lệnh tạo Glue database chạy được, deploy lại với `--parameter-overrides UseAthena=true` để thêm 3 resource (Glue database, Glue table, Athena workgroup), tổng cộng 29
- `AccessCode` là mã truy cập mà trang web và `send_photo.py` phải gửi kèm. Các lần deploy sau không cần truyền lại, SAM giữ giá trị cũ
- Xem lại mã: `aws lambda get-function-configuration --function-name get-upload-url --query Environment.Variables.ACCESS_CODE`
- Đưa trang web lên S3: `uv run python scripts\deploy_web.py`
- SAM tự tạo thêm một bucket `aws-sam-cli-managed-default-...` để chứa file triển khai. Nhớ xoá bucket này lúc dọn tài nguyên

Nếu lỗi:

| Báo lỗi | Cách xử lý |
|-|-|
| `BucketAlreadyExists` | Tên bucket là duy nhất toàn cầu. Thêm `--parameter-overrides BucketPrefix=smart-parking-24110118-v2` vào lệnh deploy, rồi sửa tên bucket trong `scripts/send_photo.py` |
| `explicit deny in a service control policy` | Gói miễn phí chặn thao tác hoặc Region đó. Kiểm tra lại `<REGION>` |
| Lỗi ở `ReservedConcurrentExecutions` | Giới hạn của tài khoản quá thấp. Để `ReserveConcurrency=false` (mặc định) |
| Stack ở trạng thái `ROLLBACK_COMPLETE` | Chạy `aws cloudformation delete-stack --stack-name smart-parking`, sửa nguyên nhân rồi deploy lại |

### A5. Kiểm tra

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
- [ ] Lambda: 4 hàm, mỗi hàm một role riêng
- [ ] Step Functions: `parking-pipeline` có 2 lần chạy `Succeeded`
- [ ] SQS: `recognition-dlq` không có message
- [ ] EventBridge: rule `parking-photo-uploaded` ở trạng thái Enabled

Cuối mỗi buổi tắt pipeline để ảnh gửi lên không tốn phí. Buổi sau bật lại bằng `enable-rule`:

```
aws events disable-rule --name parking-photo-uploaded
```

### A6. Nếu dùng lại Learner Lab

- Region `us-east-1`. Lấy credentials trong AWS Details rồi chạy `uv run python scripts\update_credentials.py` (lỗi `NoSuchBucket` khi chưa có bucket là bình thường)
- Lab cho tối đa 10 Lambda chạy cùng lúc, vượt có thể bị khoá tài khoản và xoá hết resource. Lab không cho tạo IAM role. Vì vậy thêm vào lệnh deploy: `--parameter-overrides UseLabRole=true ReserveConcurrency=true`. Khi đó SAM liệt kê 22 resource và không có `AWS::IAM::Role`
- `LabRole` phải cho phép `lambda`, `states` và `events`. Kiểm tra trước khi deploy:

```
aws iam get-role --role-name LabRole --query Role.AssumeRolePolicyDocument.Statement[].Principal
```

## B. Toàn bộ cấu hình

Cột "Cũ" là cấu hình trên tài khoản đã bị khoá. Cột "Dựng lại" là giá trị trong `infra/full-stack/template.yaml`.

### B0. Chung

| Mục | Giá trị |
|-|-|
| Region | Cũ: `us-east-1`. Tài khoản cá nhân: theo Region của project |
| Role | Cũ: `LabRole` cho mọi dịch vụ. Dựng lại: 6 role riêng, mỗi role chỉ có quyền mà code cần |
| Tag | `Project=smart-parking`, `Owner=24110118`, `Environment=dev` |
| Mạng | Không tạo VPC riêng |

### B1. S3

| Mục | Cũ | Dựng lại |
|-|-|-|
| Tên bucket | `smart-parking-24110118-use1` | `smart-parking-24110118-<REGION>` |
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

Tất cả chạy x86_64. Trần chỉ được đặt khi deploy với `ReserveConcurrency=true`, cần giới hạn tài khoản từ 17 trở lên vì AWS luôn giữ lại 10.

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
| `get-upload-url` | `BUCKET_NAME=smart-parking-24110118-<REGION>`, `UPLOAD_PREFIX=raw-images/`, `URL_EXPIRES=300` |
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
| Throttling | Rate 5, burst 10 | Rate 5, **burst 2** vì tài khoản có thể chỉ chạy được 10 Lambda cùng lúc |
| URL | Mất theo tài khoản cũ | URL mới. `send_photo.py` tự tìm theo tên API nên không phải sửa |

### B6. Step Functions, SQS, EventBridge

Phần này không có ở bản cũ. Đã chạy đúng một lượt vào và ra trên AWS ngày 02/01/2027, và 5 tình huống trên bản giả lập Step Functions.

| Resource | Cấu hình |
|-|-|
| State machine `parking-pipeline` | Standard, định nghĩa ở `infra/parking_pipeline.asl.json` |
| Retry | Quá tải: tối đa 6 lần. Lỗi khác: tối đa 2 lần. Sau đó vào DLQ |
| Queue `recognition-dlq` | Giữ message 14 ngày, mã hoá SSE-SQS |
| Rule `parking-photo-uploaded` | Sự kiện `Object Created` của bucket, prefix `raw-images/`, gửi `{bucket, key}` |

### B7. Rekognition

Không phải tạo gì. `read-text` gọi `DetectText` trên ảnh trong `crops/`.

### B8. `pipeline-v1` (không dựng lại mặc định)

Các lệnh dưới đây viết cho Learner Lab, phải đổi role, tên bucket và Region nếu dùng ở tài khoản khác.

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
| Đổi tiền tố tên bucket | `BucketPrefix` trong `infra/full-stack/template.yaml`, `BUCKET` trong `scripts/send_photo.py` |

Region không ghi trong code, script và SAM lấy từ cấu hình AWS CLI. `infra/template.yaml`, `infra/samconfig.toml`, `infra/s3-https-only-policy.json` và `tests/events/` thuộc tài khoản cũ, không dùng khi dựng lại.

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
