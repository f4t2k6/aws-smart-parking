## <u>III. Tuần 3</u>

### 1\. Pipeline và trạng thái

|Bước|Việc|Trạng thái|
|-|-|-|
|1|Train YOLO11n (trên máy cá nhân, không dùng Colab như dự kiến), export ONNX|Xong|
|2|Chụp minh chứng API trả lỗi 400 (phần thiếu của tuần 2)|Xong|
|3|Lambda `plate-detect` (container + ECR): cắt vùng biển số, lưu vào `crops/`|Xong, đang chạy v2|
|4|Lambda `read-text` + chuẩn hóa: đọc biển số ra text|Xong|
|5|Lambda `process-entry-exit` + tính phí|Xong|
|6|Nối pipeline v1: S3 event kích hoạt cả chuỗi|Xong|
|7|Bảo mật: PITR, throttling cho API, bucket chỉ nhận HTTPS|Mới xong PITR|
|8|CloudWatch dashboard + cảnh báo SNS|Chưa làm|
|9|Báo cáo tuần 3 + worklog|Đang làm|
|10|SAM template: Step Functions + SQS DLQ|Chưa làm|
|11|Athena thống kê theo giờ|Chưa làm|
|12|Trang web tĩnh trên S3|Chưa làm|

Luồng xử lý:

`raw-images/` → `plate-detect` → `crops/` → `read-text` → `process-entry-exit` → DynamoDB + `events/`

Khi có ảnh mới trong `raw-images/`, S3 tự kích hoạt Lambda `pipeline-v1`, hàm này gọi lần lượt ba Lambda xử lý. Mỗi Lambda xử lý nhận JSON, thêm kết quả của mình rồi trả JSON ra, không tự gọi Lambda khác. Nhờ vậy khi chuyển sang Step Functions không phải viết lại.

### 2\. Train YOLO11n và export ONNX

**Dataset**

* Đổi dataset vì bộ `quinnng/vietnamese-license-plates` ở tuần 2 báo "Download Unavailable"
* Bộ đang dùng: Vietnam license-plate, tác giả Tran Ngoc Xuan Tin K15 HCM, license CC BY 4.0
* 1005 ảnh (704 train / 200 valid / 101 test), 1006 biển số, 1 class

```bibtex
@misc{ vietnam-license-plate-h8t3n\_dataset,
  title = { Vietnam license-plate Dataset },
  type = { Open Source Dataset },
  author = { Tran Ngoc Xuan Tin K15 HCM },
  howpublished = { \\\\url{ https://universe.roboflow.com/tran-ngoc-xuan-tin-k15-hcm-dpuid/vietnam-license-plate-h8t3n } },
  url = { https://universe.roboflow.com/tran-ngoc-xuan-tin-k15-hcm-dpuid/vietnam-license-plate-h8t3n },
  journal = { Roboflow Universe },
  publisher = { Roboflow },
  year = { 2023 },
  month = { feb },
  note = { visited on 2026-12-26 },
}
```

**Cấu hình**

* GPU: NVIDIA GeForce RTX 3050 6GB Laptop
* `epochs=100`, `imgsz=640`, `batch=16`, `patience=20`, `single\_cls=True`
* Dừng sớm ở epoch 72, tốt nhất ở epoch 52, mất khoảng 13 phút

**Kết quả trên 200 ảnh val**

|Chỉ số|Ý nghĩa|Kết quả|
|-|-|-|
|Precision|Tỉ lệ khung model đoán là biển số thật|0.999|
|Recall|Tỉ lệ biển số thật được model tìm thấy|1.0|
|mAP50|Điểm tổng hợp, tính đúng khi IoU ≥ 0.5|1.0|
|mAP50-95|Trung bình ở 10 mức IoU từ 0.5 đến 0.95|0.767|

* Model tìm ra biển số rất chắc, nhưng mép khung chưa khít hoàn toàn
* Biểu đồ trong ảnh minh chứng 02 ghi mAP50-95 là 0.7564 vì đó là epoch cuối (72). Model đang dùng là của epoch 52, đạt 0.767
* Điểm cao một phần vì train và val cùng một nguồn, nên phải kiểm tra thêm bằng ảnh tự chụp

**Kiểm tra trên 18 ảnh tự chụp**

* Tìm đúng vùng biển số 18/18, 16 ảnh có confidence từ 0.81 đến 0.88
* Hai ảnh thấp là ảnh nghiêng nhiều: `img\_08` 0.391 và `img\_12` 0.148. Nguyên nhân có thể là lúc train không bật xoay ảnh (`degrees=0`)
* Tăng mức nới khung từ 8% lên 15% vì `img\_08` bị cắt mất phần đầu ký tự

### 3\. Lambda `plate-detect`

**Đóng gói**

* Dùng `onnxruntime` thay PyTorch để image nhẹ hơn. Model `best.onnx` nặng 10.2 MB
* Image: 285 MB khi nén, 1.11 GB khi giải nén
* Dùng Python 3.14 vì `onnxruntime` chưa có bản cho Python 3.15
* ECR repository `plate-detect`, bật `scanOnPush` để tự quét lỗ hổng bảo mật
* Lambda: 2048 MB RAM, timeout 60s, x86\_64, LabRole, gắn 3 tag

**Cách hoạt động**

* Input: `{bucket, key}`
* Output: `{bucket, key, direction, cropKey, detected, confidence}`
* Ảnh cắt lưu vào `crops/{in|out}/YYYY/MM/DD/`
* Confidence < 0.1: không báo lỗi, chuyển ảnh gốc cho Rekognition đọc

**Kết quả đo trên AWS (v1)**

|Lần gọi|Khởi tạo|Xử lý|Bị tính phí|RAM dùng|
|-|-|-|-|-|
|Đầu tiên (cold start)|9555 ms|520 ms|10076 ms|241 MB|
|Tiếp theo (warm start)|0|376 ms|377 ms|290 MB|

* Cold start chậm vì phải tạo container, nạp thư viện và model
* Model được nạp ngoài `lambda\_handler`, nên các lần gọi sau dùng lại được
* Confidence của ảnh test là 0.84, giống khi chạy trên máy

### 4\. Chọn cách đưa ảnh vào Rekognition

**Vấn đề:** lần đo đầu, ảnh gốc đọc đúng 18/18 nhưng ảnh YOLO cắt sát chỉ đúng 2/18. Rekognition đọc bị vỡ thành nhiều mảnh và mất ký tự.

**Giả thuyết:** chữ quá to so với khung ảnh.

**Thí nghiệm** (`scripts/compare\_crops.py`, 18 ảnh × 5 phương án):

|Phương án|Ảnh gửi đi|Đúng|Đọc sai|Không đọc được|
|-|-|-|-|-|
|`full`|Ảnh gốc|18/18|0|0|
|`pad15`|Cắt sát, nới 15%|0/18|0|18|
|`pad50`|Nới 50%|17/18|0|1|
|`pad100`|Nới 100%|18/18|0|0|
|`canvas`|Cắt sát, đặt giữa nền xám lớn gấp 3|18/18|0|0|

* `pad15` và `canvas` dùng cùng một vùng cắt, chỉ khác phần nền xám. Kết quả từ 0/18 lên 18/18, ủng hộ giả thuyết trên
* Bảng trên là lần chạy với luật chuẩn hóa mới nhất. Với luật cũ, `pad15` có 2 biển đọc sai và 16 biển không đọc được
* `pad15` ra 2/18 ở lần đo đầu và 0/18 ở lần sau. Hai lần lưu ảnh JPEG khác nhau, nên có thể cách cắt sát nhạy với thay đổi nhỏ của ảnh (chưa kiểm chứng riêng)

**Kết luận: chọn `canvas`**

* Chữ thừa ngoài biển số (logo xe, tên cửa hàng, số điện thoại) giảm từ 12/18 ảnh xuống 5/18 ảnh
* Trên 18 ảnh này, YOLO chưa làm tăng độ chính xác so với ảnh gốc. Lợi ích đo được là giảm chữ nhiễu
* Cập nhật `plate-detect` lên v2 để lưu ảnh `canvas` vào `crops/`

### 5\. Lambda `read-text` và chuẩn hóa biển số

* Runtime Python 3.14, 256 MB RAM, timeout 30s, đóng gói bằng zip vì không cần thư viện ngoài
* Gọi Rekognition `DetectText` trên `cropKey`, rồi đưa các dòng chữ qua `normalize.py`
* Thêm vào JSON: `plate`, `plateValid`, `ocrConfidence`, `rawText`

**Luật chuẩn hóa**

* Sắp xếp các dòng từ trên xuống, ghép dòng trên với dòng dưới
* Sửa ký tự đọc nhầm theo vị trí: vị trí phải là số thì `O` → `0`, `S` → `5`, `B` → `8`
* Dấu chấm phải đúng dạng `123.45`. Luật này chặn trường hợp mất một chữ số mà vẫn giống biển hợp lệ
* Không chắc chắn thì trả về "không đọc được", vì biển sai gây hại hơn là báo không đọc được

**Kiểm tra**

* 20 ca unit test, dùng biển số bịa
* Chạy lại thí nghiệm với luật mới: 2 biển đọc sai của `pad15` thành "không đọc được", các phương án khác không đổi
* Test trên AWS `plate-detect` → `read-text`: đúng biển số của `img\_01`

```json
{
  "direction": "out",
  "cropKey": "crops/out/2026/12/19/003432-c3e4b57b.jpg",
  "detected": true,
  "confidence": 0.84,
  "plate": "59X350\*\*\*",
  "plateValid": true,
  "ocrConfidence": 90.1,
  "rawText": \["59-X3", "50\*.\*\*"]
}
```

### 6\. Lambda `process-entry-exit` và tính phí

* Runtime Python 3.14, 256 MB RAM, timeout 30s, đóng gói bằng zip
* Nhận output của `read-text`, thêm vào JSON: `eventTime`, `action`. Khi xe ra có thêm `entryTime`, `durationMinutes`, `fee`

**Xử lý theo tình huống**

|Tình huống|Hành động|`action`|
|-|-|-|
|Ảnh `in/`, xe chưa ở trong bãi|Tạo phiên `OPEN`|`ENTRY`|
|Ảnh `in/`, xe đang ở trong bãi|Không ghi gì|`ALREADY\_INSIDE`|
|Ảnh `out/`, có phiên đang mở|Tính phí, đổi phiên sang `CLOSED`|`EXIT`|
|Ảnh `out/`, không có phiên mở|Không ghi gì|`NO\_OPEN\_SESSION`|
|Không đọc được biển số|Không ghi gì|`UNREADABLE`|

**Biểu phí** (tạm đặt, lưu trong biến môi trường nên đổi được mà không cần sửa code)

* 5.000đ cho 2 giờ đầu
* Sau đó 2.000đ mỗi giờ, lẻ giờ tính tròn lên
* Tối đa 30.000đ mỗi 24 giờ

**Thiết kế**

* Giờ vào/ra lấy từ tên file trên S3 (`raw-images/in/2026/12/26/080000-...`). Tên này do `get-upload-url` đặt lúc client xin link upload, theo giờ Việt Nam. Pipeline chạy chậm thì phí vẫn đúng, và client không tự sửa được giờ
* Xử lý lại cùng một ảnh không tạo phiên trùng và không tính phí lần hai. Cần điều này vì S3 có thể gửi một sự kiện nhiều lần
* Ghi DynamoDB có điều kiện: không ghi đè phiên đã có, và một phiên chỉ đóng được một lần
* Mỗi lượt `ENTRY` hoặc `EXIT` ghi một file JSON vào `events/dt=YYYY-MM-DD/`, để Athena thống kê theo giờ

**Kiểm tra**

* 11 ca unit test cho hàm tính phí. Tổng cộng cả repo lúc này là 31 ca
* Test trên AWS với biển số bịa: vào 08:00, ra 11:30

```json
{
  "plate": "59X123456",
  "action": "EXIT",
  "entryTime": "2026-12-26T08:00:00+07:00",
  "eventTime": "2026-12-26T11:30:00+07:00",
  "durationMinutes": 210,
  "fee": 9000
}
```

* Tính tay: 3 giờ 30 phút làm tròn thành 4 giờ. 5.000đ cho 2 giờ đầu + 2 giờ × 2.000đ = 9.000đ
* Trên AWS đã test `ENTRY` và `EXIT`. Các tình huống còn lại mới chạy trên AWS giả lập (moto)

### 7\. Pipeline v1: S3 tự kích hoạt cả chuỗi

**Luồng xử lý**

1. Client gọi API `POST /upload-url` để xin link, rồi upload ảnh vào `raw-images/`
2. S3 gọi Lambda `pipeline-v1`
3. `pipeline-v1` gọi lần lượt `plate-detect` → `read-text` → `process-entry-exit`, lấy output của hàm trước làm input cho hàm sau
4. Kết quả nằm trong DynamoDB và `events/`

**Cấu hình**

* Lambda `pipeline-v1`: Python 3.14, 256 MB RAM, timeout 150s, vì phải chờ cả ba hàm con
* S3 event `s3:ObjectCreated:\*`, lưu trong `infra/s3-notification.json`
* Bộ lọc prefix `raw-images/`. Pipeline cũng ghi file vào `crops/` và `events/` trong cùng bucket, không có bộ lọc thì mỗi file đó lại kích hoạt pipeline, thành vòng lặp tốn tiền
* Cấp quyền cho S3 gọi Lambda bằng `add-permission`, giới hạn đúng bucket và account của project

**Xử lý lỗi**

* Hàm con lỗi thì dừng cả chuỗi. Code kiểm tra trường `FunctionError`, vì `StatusCode` vẫn là 200 khi có lỗi
* Hạn chế của v1: ảnh xử lý lỗi chưa được lưu lại để chạy lại. Phần này sẽ làm với Step Functions và SQS DLQ

**Kiểm tra**

* 3 ca unit test cho `pipeline-v1`. Tổng cộng cả repo là 34 ca
* `scripts/send\_photo.py` giả lập camera ở cổng: xin link, upload ảnh, chờ kết quả. Script che 3 số cuối của biển số khi in ra màn hình
* Test trọn vẹn trên AWS với `img\_01`:

|Lượt|Giờ|Kết quả|Thời gian gửi|Phí|Chờ kết quả|
|-|-|-|-|-|-|
|Vào|17:35:29|`ENTRY`|-|-|7 giây|
|Ra|17:37:18|`EXIT`|1 phút|5.000đ|5 giây|

* Phí đúng vì xe gửi dưới 2 giờ. Thời gian chờ được tính từ lúc upload xong đến lúc có file trong `events/`

### 8\. Bảo mật

* Bật PITR cho `ParkingSessions` để khôi phục bảng về một thời điểm trước đó
* Repo public không chứa ảnh gốc, biển số thật hay credentials. `data/raw/`, `build/` nằm trong `.gitignore`
* `scripts/update\_credentials.py` lấy credentials của Learner Lab từ clipboard, lưu ngoài repo và không in ra màn hình

### 9\. Lỗi đã gặp và cách sửa

|Lỗi|Nguyên nhân|Cách sửa|
|-|-|-|
|File dataset chỉ có 5 KB|Roboflow không cho tải bộ `quinnng`|Đổi dataset|
|Kết quả train lưu sang folder của project khác|Tham số `project` không có đường dẫn đầy đủ|Dùng đường dẫn tuyệt đối|
|`AccessDenied` với policy `voc-cancel-cred`|Credentials của phiên Lab cũ hết hạn|Start Lab, chạy `update\_credentials.py`|
|`No module named 'normalize'`|File zip thiếu `normalize.py`|Đóng gói lại, kiểm tra bằng `python -m zipfile -l`|
|`onnxruntime` không cài được trong repo|Repo dùng Python 3.15|Chuyển repo sang Python 3.14|

Lambda trả `StatusCode: 200` ngay cả khi code bị lỗi. Phải xem thêm trường `FunctionError`.

### 10\. Minh chứng (`docs/evidence/week3/`)

|Ảnh|Nội dung|
|-|-|
|01|Bật PITR cho `ParkingSessions`|
|02|Biểu đồ train YOLO11n|
|03|Image `plate-detect:v1` trên ECR|
|04|Log Lambda `plate-detect`: cold start và warm start|
|05|Ảnh cắt trong `crops/`|
|06|20 ca test chuẩn hóa biển số|
|07|So sánh 5 cách đưa ảnh vào Rekognition|
|08|Kết quả Lambda `read-text` (đã che 3 số cuối)|
|09|31 ca test của cả repo (tính đến bước 5)|
|10|Phiên `CLOSED` trong DynamoDB, phí 9.000đ|
|11|File sự kiện trong `events/`|
|12|S3 kích hoạt Lambda `pipeline-v1`|
|13|Test trọn vẹn: xe vào và xe ra với ảnh thật (đã che 3 số cuối)|



