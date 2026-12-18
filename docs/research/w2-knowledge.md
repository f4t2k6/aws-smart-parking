# Untitled

## <u>III. Tuần 2</u>

### 1\. Kiến thức

* Partition key: chia data thành nhiều ngăn, nó quyết định item nằm ở ngăn nào (mỗi biển số = một ngăn). Query đi thẳng tới ngăn đó, tốc độ như nhau trên mọi độ lớn
* Sort key: thứ tự trong mỗi ngăn, vì 1 xe có thể gửi nhiều lần trong ngày, nên để phân biệt giữa các dòng và không bị ghi đè
* presigned URL: Bucket S3 là private, user ngoại không upload vào được. Lambda (quyền LabRole) ký sẵn “vé vào” tạm thời - 1 URL cho PUT 1 file vào 1 đường dẫn trong 5 phút. Client cầm URL đó upload thằng vào S3, không đi qua Lambda

### 2\. Text tổng hợp những thứ đã làm

#### a. Bộ ảnh biển số Test tự chụp

* Bản thân tự làm:

  * Chụp 18 ảnh biển số xe máy (loại biển số 2 hàng)
* Claude gợi ý, bản thân follow - Tạo folder data/

  * raw (ảnh gốc + ground\_truth.csv)
  * samples (ảnh mờ trình bày trong GitHub)
  * metadata.csv (thông tin tên file, ngày chụp, biển số… để minh chứng cho báo cáo)

#### b. Setup DynamoDB table hoạt động giữ xe

* Claude gợi ý, bản thân follow - Table: ParkingSessions

  * Partition key: plate - String
  * Sort key: entryTime - String
  * Tags:

    * `Project` = `smart-parking`
    * `Owner` = `24110118`
    * `Environment` = `dev`

#### c. Setup Lambda

* Claude gợi ý, bản thân follow - Tạo function get-upload-url

  * Runtime: Python 3.15
  * Execution role: LabRole
  * Code - lambdafunction.py → dùng code của src/lambdas/get\_upload\_url/app.py
  * Envinronment variables

    * `BUCKET\_NAME`
    * `UPLOAD\_PREFIX`
    * `URL\_EXPIRES`
* Test event ‘in-jpeg’ và thử upload thật bằng URL thành công (docs/evidence/week2/)

