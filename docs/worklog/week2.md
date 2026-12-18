

|Ngày|Việc làm|Vai trò|Số giờ|
|-|-|-|-|
|17/12|- Chụp và chọn lọc 15 ảnh biển số xe máy 2 dòng<br />- Tạo data/raw (private) chứa 15 ảnh gốc và ground\_truth.csv<br />- Tạo data/metadata.csv chứa thông tin về thời gian, môi trường... (trừ thông tin biển số) của ảnh chụp<br />- Tạo data/samples chứa 3 ảnh biển số đã che mờ, dùng để minh chứng báo cáo và show trong repository|Data Engineer|2h|
|18/12|- Thiết kế khóa chính và tạo bảng DynamoDB 'ParkingSessions'<br />(docs/evidence/week2/)|Cloud/DevOps Engineer|1h|
|18/12|- Thêm 3 ảnh biển số raw mới vào tập Test, cập nhật thêm cho ground\_truth.csv và metadata.csv|Data Engineer|0.5h|
|18/12|- Khởi tạo môi trường uv<br />- Viết và triển khai Lambda `get-upload-url` sinh presigned URL (PUT, 5 phút) vào `raw-images/{in,out}/YYYY/MM/DD/`<br />- Test upload thực tế bằng curl<br />(`src/lambdas/get\\\\\\\\\\\\\\\_upload\\\\\\\\\\\\\\\_url/app.py`)|Backend Developer|2h|
|19/12|- Tạo HTTP API `smart-parking-api`<br />- Route `POST /upload-url` tích hợp Lambda `get-upload-url`<br />- Bật CORS<br />- Test end-to-end bằng curl (200) và kiểm tra lỗi đầu vào (400)<br />(docs/evidence/week2/06–10)|Cloud/DevOps Engineer|2h|
|19/12|- Tìm hiểu vai trò YOLO trong pipeline (cắt vùng biển số trước Rekognition) và hướng triển khai ONNX trên Lambda<br />- Chuẩn bị dataset Roboflow `quinnng/vietnamese-license-plates`, dựng notebook Colab huấn luyện YOLO11n (chưa chạy)<br />(`notebooks/train\_yolo\_plate.ipynb`)|ML Engineer|1h|



