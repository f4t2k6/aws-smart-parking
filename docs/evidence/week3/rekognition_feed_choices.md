\# Select which image options to feed to Rekognition

|**Phương án**|**Ảnh gửi đi**|
|-|-|
|full|Ảnh gốc, không dùng YOLO|
|pad15|Cắt sát như hiện tại|
|pad50|Cắt rộng hơn, nới 50% mỗi phía|
|pad100|Nới 100% mỗi phía|
|canvas|Cắt sát rồi đặt giữa nền xám lớn gấp 3|



\# Executed file: aws-smart-parking\\scripts\\compare\_crops.py

img\_01.jpg  full=OK    pad15=-     pad50=-     pad100=OK    canvas=OK   

img\_02.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_03.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_04.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_05.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_06.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_07.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_08.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_09.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_10.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_11.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_12.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_13.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_14.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_15.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_16.jpg  full=OK    pad15=WRONG pad50=OK    pad100=OK    canvas=OK   

img\_17.jpg  full=OK    pad15=-     pad50=OK    pad100=OK    canvas=OK   

img\_18.jpg  full=OK    pad15=WRONG pad50=OK    pad100=OK    canvas=OK   



option      easy  medium    hard   TOTAL  wrong  unread

full         8/8     9/9     1/1   18/18      0       0

pad15        0/8     0/9     0/1    0/18      2      16

pad50        7/8     9/9     1/1   17/18      0       1

pad100       8/8     9/9     1/1   18/18      0       0

canvas       8/8     9/9     1/1   18/18      0       0

