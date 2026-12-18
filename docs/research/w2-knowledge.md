# upload .md

## <u>III. Tuần 2</u>

### 1. Kiến thức

- Partition key: chia data thành nhiều ngăn, nó quyết định item nằm ở ngăn nào (mỗi biển số = một ngăn). Query đi thẳng tới ngăn đó, tốc độ như nhau trên mọi độ lớn
- Sort key: thứ tự trong mỗi ngăn, vì 1 xe có thể gửi nhiều lần trong ngày, nên để phân biệt giữa các dòng và không bị ghi đè
- presigned URL: Bucket S3 là private, user ngoại không upload vào được. Lambda (quyền LabRole) ký sẵn “vé vào” tạm thời - 1 URL cho PUT 1 file vào 1 đường dẫn trong 5 phút. Client cầm URL đó upload thằng vào S3, không đi qua Lambda
- API Gateway: Lambda chỉ gọi được từ Console, thế nên API Gateway sẽ cấp cho địa chỉ HTTPS công khai để web, camera hay curl gọi vào → API Gateway chuyển request cho Lambda → trả về kết quả
- YOLO: trong project dùng để tìm ra khung chứa biển số, cắt riêng vùng đó rồi mới đưa cho Rekognition. Train trên Google Colab, AWS chạy model đã train thôi

### 2. Text tổng hợp những thứ đã làm

#### a. Bộ ảnh biển số Test tự chụp

- Bản thân tự làm:
    - Chụp 18 ảnh biển số xe máy (loại biển số 2 hàng)
- Claude gợi ý, bản thân follow và đánh giá - Tạo folder data/
    - raw (ảnh gốc + ground_truth.csv)
    - samples (ảnh mờ trình bày trong GitHub)
    - metadata.csv (thông tin tên file, ngày chụp, biển số… để minh chứng cho báo cáo)

#### b. Setup DynamoDB table hoạt động giữ xe

- Claude gợi ý, bản thân follow và đánh giá - Table: ParkingSessions
- Partition key: plate - String
- Sort key: entryTime - String
- Tags:
    - `Project` = `smart-parking`
    - `Owner` = `24110118`
    - `Environment` = `dev`

#### c. Setup Lambda

- Claude gợi ý, bản thân follow và đánh giá - Tạo function get-upload-url
- Runtime: Python 3.15
- Execution role: LabRole
- Code - lambdafunction.py → dùng code của src/lambdas/get_upload_url/app.py
- Envinronment variables
    - `BUCKET_NAME`
    - `UPLOAD_PREFIX`
    - `URL_EXPIRES`
- Test event ‘in-jpeg’ và thử upload thật bằng URL thành công (docs/evidence/week2/)

#### c. Setup API Gateway

- Claude gợi ý, bản thân follow và đánh giá - tạo POST /upload-url
- Sử dụng HTTP API thay vì REST API
    - Rẻ hơn, độ trễ thấp hơn, cấu hình đơn giản
    - API key, cache, sửa request/response không cần
- API name: `smart-parking-api`
- Configure routes: Method POST, Resource path `/upload-url`, Integration target `get-upload-url`
- Integrations: function `get-upload-url`
- CORS:
    - Access-Control-Allow-Origin: `*`
    - Access-Control-Allow-Methods: `POST`, `OPTIONS`
    - Access-Control-Allow-Headers: `content-type`

→ API trả URL, PUT nhận `200 OK` lúc 17:34:36 GMT, và file `003432-c3e4b57b.jpg` (398.8 KB) nằm đúng trong `raw-images/out/2026/12/19/`

#### c. Train YOLO với Dataset đã tìm

- Dataset: https://universe.roboflow.com/quinnng/vietnamese-license-plates
    - Số ảnh: 1005
    - Classes: 1 - Vietnam license-plate - v1 2023-02-13 9:39pm
    - Citation:
        
        ```
        @misc{ vietnamese-license-plates_dataset,
          title = { Vietnamese License Plates Dataset },
          type = { Open Source Dataset },
          author = { QuinnNg },
          howpublished = { \url{ https://universe.roboflow.com/quinnng/vietnamese-license-plates } },
          url = { https://universe.roboflow.com/quinnng/vietnamese-license-plates },
          journal = { Roboflow Universe },
          publisher = { Roboflow },
          year = { 2024 },
          month = { may },
          note = { visited on 2026-12-19 },
        }
        ```
        
- Model: YOLO v11n