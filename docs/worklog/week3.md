

|Ngày|Việc làm|Vai trò|Số giờ|
|-|-|-|-|
|26/12|- Lập pipeline 12 bước cho tuần 3 và phần còn thiếu của tuần 2<br />- Bật Point-in-time recovery (PITR) cho bảng DynamoDB `ParkingSessions`<br />(`docs/evidence/week3/01`)|Cloud/DevOps Engineer|1h|
|26/12|- Đổi dataset sang Roboflow `vietnam-license-plate-h8t3n` (1005 ảnh, CC BY 4.0) vì bộ `quinnng` ở tuần 2 không tải được<br />- Chuyển từ Colab sang train YOLO11n trên máy cá nhân (RTX 3050 6GB), export ONNX<br />- Kết quả val: Precision 0.999, Recall 1.0, mAP50 1.0, mAP50-95 0.767<br />(`docs/evidence/week3/02`)|ML Engineer|1.5h|
|26/12|- Viết `detector.py` chạy model bằng onnxruntime, tìm đúng vùng biển số trên 18/18 ảnh tự chụp<br />- Đóng gói Docker image, đẩy lên ECR, tạo Lambda `plate-detect` (container)<br />- Test trên AWS với ảnh thật trong S3, ảnh cắt được lưu vào `crops/`<br />(`src/lambdas/plate\_detect/`, `docs/evidence/week3/03–05`)|Cloud/DevOps Engineer|2h|
|26/12|- Viết hàm chuẩn hóa biển số Việt Nam và 20 ca unit test (pytest)<br />- So sánh 5 cách đưa ảnh vào Rekognition trên 18 ảnh tự chụp, chọn phương án `canvas` (18/18)<br />- Cập nhật `plate-detect` lên v2, tạo Lambda `read-text`<br />- Test nối `plate-detect` → `read-text` trên AWS, đọc đúng biển số của ảnh test<br />(`src/lambdas/read\_text/`, `tests/test\_normalize.py`, `scripts/compare\_crops.py`, `docs/evidence/week3/06`, `rekognition\_feed\_choices.md`)|Backend Developer|2.5h|
|26/12|- Rà lại thay đổi trước khi commit (biển số thật, credentials), tổng hợp kiến thức và viết worklog tuần 3<br />(`docs/research/w3-knowledge.md`, `docs/worklog/week3.md`)|Project Manager|1h|



