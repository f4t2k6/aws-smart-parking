|Ngày|Việc làm|Vai trò|Số giờ|
|-|-|-|-|
|01/01|- Bật throttling cho HTTP API `smart-parking-api`: 5 request/giây, burst 10<br />- Viết script gửi 60 request cùng lúc, so sánh trước và sau khi bật: từ 60/60 nhận `200` thành 23 nhận `200` và 37 nhận `429`<br />(`scripts/test_throttling.py`, `docs/evidence/week4/01`)|Cloud/DevOps Engineer|0.5h|
|01/01|- Gắn bucket policy từ chối mọi request không dùng HTTPS<br />- Kiểm tra bằng cùng một lệnh `aws s3 ls`: qua HTTP nhận `AccessDenied`, qua HTTPS chạy bình thường<br />(`infra/s3-https-only-policy.json`, `docs/evidence/week4/03–04`)|Cloud/DevOps Engineer|0.5h|
