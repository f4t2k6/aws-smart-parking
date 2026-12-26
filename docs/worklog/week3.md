

|Ngày|Việc làm|Vai trò|Số giờ|
|-|-|-|-|
|26/12|- Lập pipeline 12 bước cho tuần 3 và phần còn thiếu của tuần 2<br />- Bật Point-in-time recovery (PITR) cho bảng DynamoDB `ParkingSessions`<br />(`docs/evidence/week3/01`)|Cloud/DevOps Engineer|1h|
|26/12|- Đổi dataset sang Roboflow `vietnam-license-plate-h8t3n` (1005 ảnh, CC BY 4.0) vì bộ `quinnng` ở tuần 2 không tải được<br />- Chuyển từ Colab sang train YOLO11n trên máy cá nhân (RTX 3050 6GB), export ONNX<br />- Kết quả val: Precision 0.999, Recall 1.0, mAP50 1.0, mAP50-95 0.767<br />(`docs/evidence/week3/02`)|ML Engineer|1.5h|
|26/12|- Viết `detector.py` chạy model bằng onnxruntime, tìm đúng vùng biển số trên 18/18 ảnh tự chụp<br />- Đóng gói Docker image, đẩy lên ECR, tạo Lambda `plate-detect` (container)<br />- Test trên AWS với ảnh thật trong S3, ảnh cắt được lưu vào `crops/`<br />(`src/lambdas/plate\_detect/`, `docs/evidence/week3/03–05`)|Cloud/DevOps Engineer|2h|
|26/12|- Viết hàm chuẩn hóa biển số Việt Nam và 20 ca unit test (pytest)<br />- So sánh 5 cách đưa ảnh vào Rekognition trên 18 ảnh tự chụp, chọn phương án `canvas` (18/18)<br />- Cập nhật `plate-detect` lên v2, tạo Lambda `read-text`<br />- Test nối `plate-detect` → `read-text` trên AWS, đọc đúng biển số của ảnh test<br />(`src/lambdas/read\_text/`, `tests/test\_normalize.py`, `scripts/compare\_crops.py`, `docs/evidence/week3/06–08`)|Backend Developer|2.5h|
|26/12|- Viết hàm tính phí theo thời gian gửi (5.000đ cho 2 giờ đầu, sau đó 2.000đ/giờ, tối đa 30.000đ mỗi 24 giờ)<br />- Tạo Lambda `process-entry-exit`: mở và đóng phiên gửi xe trong DynamoDB, ghi sự kiện vào `events/` trên S3<br />- Test trên AWS một lượt vào và ra: 210 phút, phí 9.000đ, đúng như tính tay<br />(`src/lambdas/process\_entry\_exit/`, `tests/test\_fee.py`, `docs/evidence/week3/09–11`)|Backend Developer|1h|
|26/12|- Tạo Lambda điều phối `pipeline-v1`: gọi lần lượt `plate-detect` → `read-text` → `process-entry-exit`, hàm con lỗi thì dừng cả chuỗi<br />- Cấu hình S3 tự kích hoạt `pipeline-v1` khi có ảnh mới trong `raw-images/`<br />- Viết script `send\_photo.py` giả lập camera ở cổng, test trọn vẹn với ảnh thật: xe vào và xe ra đều đúng, phí 5.000đ<br />(`src/lambdas/pipeline\_v1/`, `infra/s3-notification.json`, `scripts/send\_photo.py`, `tests/test\_pipeline.py`, `docs/evidence/week3/12–13`)|Cloud/DevOps Engineer|2h|
|26/12|- Rà lại thay đổi trước khi commit (biển số không leak biển thật, credentials), tổng hợp kiến thức và viết worklog tuần 3<br />(`docs/research/w3-knowledge.md`, `docs/worklog/week3.md`)|Project Manager|1h|



