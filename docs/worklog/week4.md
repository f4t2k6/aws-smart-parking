|Ngày|Việc làm|Vai trò|Số giờ|
|-|-|-|-|
|01/01|- Rà soát phản hồi của GVHD ở tuần 3, liệt kê phần còn thiếu và sắp lại thứ tự công việc|Project Manager|0.5h|
|01/01|- Bật throttling cho HTTP API `smart-parking-api`: 5 request/giây, burst 10<br />- Viết script gửi 60 request cùng lúc, so sánh trước và sau khi bật: từ 60/60 nhận `200` thành 23 nhận `200` và 37 nhận `429`<br />(`scripts/test_throttling.py`, `docs/evidence/week4/01`)|Cloud/DevOps Engineer|0.5h|
|01/01|- Gắn bucket policy từ chối mọi request không dùng HTTPS<br />- Kiểm tra bằng cùng một lệnh `aws s3 ls`: qua HTTP nhận `AccessDenied`, qua HTTPS chạy bình thường<br />(`infra/s3-https-only-policy.json`, `docs/evidence/week4/03–04`)|Cloud/DevOps Engineer|0.5h|
|01/01|- Tìm nguyên nhân tài khoản Learner Lab bị khoá, đối chiếu README của Lab, điều chỉnh thiết kế theo giới hạn 10 Lambda chạy cùng lúc|Cloud/DevOps Engineer|0.5h|
|01/01|- Pipeline v2 bằng Step Functions và SQS DLQ, SAM template cho toàn hệ thống, runbook dựng lại. Chưa deploy lên AWS<br />(`infra/parking_pipeline.asl.json`, `infra/full-stack/`, `docs/runbook/aws-rebuild.md`)|Cloud/DevOps Engineer|1h|
|01/01|- Trang web tĩnh: gửi ảnh, thống kê theo ngày, danh sách phiên; kiểm thử trên trình duyệt với dữ liệu giả<br />(`web/`, `tests/web/`, `docs/evidence/week4/06–08`)|Frontend Developer|1h|
|02/01|- So sánh chi phí v1 và v2, chạy lại test Step Functions, cập nhật tài liệu, viết báo cáo tuần 4<br />(`tests/stepfunctions/`, `docs/evidence/week4/05`)|Project Manager|1h|
|02/01|- Mở tài khoản AWS cá nhân gói Free để thay Learner Lab, xác nhận credit và thời hạn: còn $100, hết hạn 02/07/2027<br />- Liệt kê rủi ro của gói Free trước khi dựng lại hệ thống<br />(`docs/evidence/week4/09`)|Cloud/DevOps Engineer|0.5h|
|02/01|- Dựng lại hệ thống trên tài khoản cá nhân: đẩy image `plate-detect:v2` lên ECR, tạo 19 tài nguyên bằng SAM<br />- Chạy thử một xe vào và ra qua Step Functions: 2 lần `SUCCEEDED`, phí 5.000đ, DLQ không có message<br />(`infra/full-stack/`, `docs/evidence/week4/10–14`)|Cloud/DevOps Engineer|2h|
