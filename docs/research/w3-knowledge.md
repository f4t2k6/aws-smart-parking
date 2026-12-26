## <u>III. Tuần 3</u>

### 1. Pipeline và trạng thái

| Bước | Việc | Trạng thái |
|-|-|-|
| 1 | Train YOLO11n (trên máy cá nhân, không dùng Colab như dự kiến), export ONNX | Xong |
| 2 | Chụp minh chứng API trả lỗi 400 (phần thiếu của tuần 2) | Xong |
| 3 | Lambda `plate-detect` (container + ECR): cắt vùng biển số, lưu vào `crops/` | Xong, đang chạy v2 |
| 4 | Lambda `read-text` + chuẩn hóa: đọc biển số ra text | Xong |
| 5 | Lambda `process-entry-exit` + tính phí | Đã có code, chưa chạy trên AWS |
| 6 | Nối pipeline v1: S3 event kích hoạt cả chuỗi | Chưa làm |
| 7 | Bảo mật: PITR, throttling cho API, bucket chỉ nhận HTTPS | Mới xong PITR |
| 8 | CloudWatch dashboard + cảnh báo SNS | Chưa làm |
| 9 | Báo cáo tuần 3 + worklog | Đang làm |
| 10 | SAM template: Step Functions + SQS DLQ | Chưa làm |
| 11 | Athena thống kê theo giờ | Chưa làm |
| 12 | Trang web tĩnh trên S3 | Chưa làm |

Luồng xử lý:

`raw-images/` → `plate-detect` → `crops/` → `read-text` → `process-entry-exit` → DynamoDB + `events/`

Hiện tại từng Lambda vẫn được gọi bằng tay. Mỗi Lambda nhận JSON, thêm kết quả của mình rồi trả JSON ra, không tự gọi Lambda khác. Nhờ vậy khi chuyển sang Step Functions không phải viết lại.

### 2. Train YOLO11n và export ONNX

**Dataset**

- Đổi dataset vì bộ `quinnng/vietnamese-license-plates` ở tuần 2 báo "Download Unavailable"
- Bộ đang dùng: Vietnam license-plate, tác giả Tran Ngoc Xuan Tin K15 HCM, license CC BY 4.0
- 1005 ảnh (704 train / 200 valid / 101 test), 1006 biển số, 1 class

```bibtex
@misc{ vietnam-license-plate-h8t3n_dataset,
  title = { Vietnam license-plate Dataset },
  type = { Open Source Dataset },
  author = { Tran Ngoc Xuan Tin K15 HCM },
  howpublished = { \url{ https://universe.roboflow.com/tran-ngoc-xuan-tin-k15-hcm-dpuid/vietnam-license-plate-h8t3n } },
  url = { https://universe.roboflow.com/tran-ngoc-xuan-tin-k15-hcm-dpuid/vietnam-license-plate-h8t3n },
  journal = { Roboflow Universe },
  publisher = { Roboflow },
  year = { 2023 },
  month = { feb },
  note = { visited on 2026-12-26 },
}
```

**Cấu hình**

- GPU: NVIDIA GeForce RTX 3050 6GB Laptop
- `epochs=100`, `imgsz=640`, `batch=16`, `patience=20`, `single_cls=True`
- Dừng sớm ở epoch 72, tốt nhất ở epoch 52, mất khoảng 13 phút

**Kết quả trên 200 ảnh val**

| Chỉ số | Ý nghĩa | Kết quả |
|-|-|-|
| Precision | Tỉ lệ khung model đoán là biển số thật | 0.999 |
| Recall | Tỉ lệ biển số thật được model tìm thấy | 1.0 |
| mAP50 | Điểm tổng hợp, tính đúng khi IoU ≥ 0.5 | 1.0 |
| mAP50-95 | Trung bình ở 10 mức IoU từ 0.5 đến 0.95 | 0.767 |

- Model tìm ra biển số rất chắc, nhưng mép khung chưa khít hoàn toàn
- Điểm cao một phần vì train và val cùng một nguồn, nên phải kiểm tra thêm bằng ảnh tự chụp

**Kiểm tra trên 18 ảnh tự chụp**

- Tìm đúng vùng biển số 18/18, 16 ảnh có confidence từ 0.81 đến 0.88
- Hai ảnh thấp là ảnh nghiêng nhiều: `img_08` 0.391 và `img_12` 0.148. Nguyên nhân có thể là lúc train không bật xoay ảnh (`degrees=0`)
- Tăng mức nới khung từ 8% lên 15% vì `img_08` bị cắt mất phần đầu ký tự

### 3. Lambda `plate-detect`

**Đóng gói**

- Dùng `onnxruntime` thay PyTorch để image nhẹ hơn. Model `best.onnx` nặng 10.2 MB
- Image: 285 MB khi nén, 1.11 GB khi giải nén
- Dùng Python 3.14 vì `onnxruntime` chưa có bản cho Python 3.15
- ECR repository `plate-detect`, bật `scanOnPush` để tự quét lỗ hổng bảo mật
- Lambda: 2048 MB RAM, timeout 60s, x86_64, LabRole, gắn 3 tag

**Cách hoạt động**

- Input: `{bucket, key}`
- Output: `{bucket, key, direction, cropKey, detected, confidence}`
- Ảnh cắt lưu vào `crops/{in|out}/YYYY/MM/DD/`
- Confidence < 0.1: không báo lỗi, chuyển ảnh gốc cho Rekognition đọc

**Kết quả đo trên AWS (v1)**

| Lần gọi | Khởi tạo | Xử lý | Bị tính phí | RAM dùng |
|-|-|-|-|-|
| Đầu tiên (cold start) | 9555 ms | 520 ms | 10076 ms | 241 MB |
| Tiếp theo (warm start) | 0 | 376 ms | 377 ms | 290 MB |

- Cold start chậm vì phải tạo container, nạp thư viện và model
- Model được nạp ngoài `lambda_handler`, nên các lần gọi sau dùng lại được
- Confidence của ảnh test là 0.84, giống khi chạy trên máy

### 4. Chọn cách đưa ảnh vào Rekognition

**Vấn đề:** lần đo đầu, ảnh gốc đọc đúng 18/18 nhưng ảnh YOLO cắt sát chỉ đúng 2/18. Rekognition đọc bị vỡ thành nhiều mảnh và mất ký tự.

**Giả thuyết:** chữ quá to so với khung ảnh.

**Thí nghiệm** (`scripts/compare_crops.py`, 18 ảnh × 5 phương án):

| Phương án | Ảnh gửi đi | Đúng | Đọc sai | Không đọc được |
|-|-|-|-|-|
| `full` | Ảnh gốc | 18/18 | 0 | 0 |
| `pad15` | Cắt sát, nới 15% | 0/18 | 2 | 16 |
| `pad50` | Nới 50% | 17/18 | 0 | 1 |
| `pad100` | Nới 100% | 18/18 | 0 | 0 |
| `canvas` | Cắt sát, đặt giữa nền xám lớn gấp 3 | 18/18 | 0 | 0 |

- `pad15` và `canvas` dùng cùng một vùng cắt, chỉ khác phần nền xám. Kết quả từ 0/18 lên 18/18, ủng hộ giả thuyết trên
- `pad15` ra 2/18 ở lần đo đầu và 0/18 ở lần sau. Hai lần lưu ảnh JPEG khác nhau, nên có thể cách cắt sát nhạy với thay đổi nhỏ của ảnh (chưa kiểm chứng riêng)

**Kết luận: chọn `canvas`**

- Chữ thừa ngoài biển số (logo xe, tên cửa hàng, số điện thoại) giảm từ 12/18 ảnh xuống 5/18 ảnh
- Trên 18 ảnh này, YOLO chưa làm tăng độ chính xác so với ảnh gốc. Lợi ích đo được là giảm chữ nhiễu
- Cập nhật `plate-detect` lên v2 để lưu ảnh `canvas` vào `crops/`

### 5. Lambda `read-text` và chuẩn hóa biển số

- Runtime Python 3.14, 256 MB RAM, timeout 30s, đóng gói bằng zip vì không cần thư viện ngoài
- Gọi Rekognition `DetectText` trên `cropKey`, rồi đưa các dòng chữ qua `normalize.py`
- Thêm vào JSON: `plate`, `plateValid`, `ocrConfidence`, `rawText`

**Luật chuẩn hóa**

- Sắp xếp các dòng từ trên xuống, ghép dòng trên với dòng dưới
- Sửa ký tự đọc nhầm theo vị trí: vị trí phải là số thì `O` → `0`, `S` → `5`, `B` → `8`
- Dấu chấm phải đúng dạng `123.45`. Luật này chặn trường hợp mất một chữ số mà vẫn giống biển hợp lệ
- Không chắc chắn thì trả về "không đọc được", vì biển sai gây hại hơn là báo không đọc được

**Kiểm tra**

- 20 ca unit test, dùng biển số bịa
- Chạy lại luật mới trên dữ liệu của thí nghiệm: 2 biển đọc sai của `pad15` thành "không đọc được", các phương án khác không đổi
- Test trên AWS `plate-detect` → `read-text`: đúng biển số của `img_01`

```json
{
  "direction": "out",
  "cropKey": "crops/out/2026/12/19/003432-c3e4b57b.jpg",
  "detected": true,
  "confidence": 0.84,
  "plate": "59X350***",
  "plateValid": true,
  "ocrConfidence": 90.1,
  "rawText": ["59-X3", "50*.**"]
}
```

### 6. Bảo mật

- Bật PITR cho `ParkingSessions` để khôi phục bảng về một thời điểm trước đó
- Repo public không chứa ảnh gốc, biển số thật hay credentials. `data/raw/`, `build/` nằm trong `.gitignore`
- `scripts/update_credentials.py` lấy credentials của Learner Lab từ clipboard, lưu ngoài repo và không in ra màn hình

### 7. Lỗi đã gặp và cách sửa

| Lỗi | Nguyên nhân | Cách sửa |
|-|-|-|
| File dataset chỉ có 5 KB | Roboflow không cho tải bộ `quinnng` | Đổi dataset |
| Kết quả train lưu sang folder của project khác | Tham số `project` không có đường dẫn đầy đủ | Dùng đường dẫn tuyệt đối |
| `AccessDenied` với policy `voc-cancel-cred` | Credentials của phiên Lab cũ hết hạn | Start Lab, chạy `update_credentials.py` |
| `No module named 'normalize'` | File zip thiếu `normalize.py` | Đóng gói lại, kiểm tra bằng `python -m zipfile -l` |
| `onnxruntime` không cài được trong repo | Repo dùng Python 3.15 | Chuyển repo sang Python 3.14 |

Lambda trả `StatusCode: 200` ngay cả khi code bị lỗi. Phải xem thêm trường `FunctionError`.
