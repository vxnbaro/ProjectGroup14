# ProjectGroup14 • Kho dữ liệu giao thông

Dự án CheckData khảo sát phương tiện và người lái trong dữ liệu tai nạn giai đoạn 2004–2011. [Mô hình chiều P04](docs/P04.md) đếm mỗi dòng nguồn là một lượt phương tiện. Chưa có khóa xác nhận số vụ tai nạn riêng biệt.

## MySQL

P05 đã tạo `projectgroup14_staging` và `projectgroup14_dw` trên MySQL84 tại `127.0.0.1:3306`. [Kiểm tra bản đã triển khai](sql/04_check.sql) hoặc xem [hướng dẫn tạo mới](docs/P05.md). Kiểm tra CSV chạy độc lập với MySQL.

Trong MySQL Workbench, kiểm tra phiên bản, cổng và tài khoản đã xác thực bằng truy vấn chỉ đọc sau.

```sql
SELECT VERSION() AS server_version, @@port AS server_port, CURRENT_USER() AS authenticated_account;
```

Không lưu mật khẩu trong mã nguồn hoặc tài liệu.

## Chạy kiểm tra trên Windows

Đặt bản gốc Vehicle.csv cạnh README.md. Dữ liệu không nằm trong Git. Chạy từ thư mục dự án bằng PowerShell. Máy đã có môi trường chỉ cần chạy hai dòng cuối.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_p00.py
```

Kết quả mong đợi gồm ba dòng PASS cho cấu trúc và Git, SHA-256 và kết quả đọc CSV. Nếu mã băm khác, giữ riêng bản đang có và đối chiếu lại nguồn trước khi xử lý.

## Tổ chức dự án

| Đường dẫn | Mục đích |
|---|---|
| Vehicle.csv | Bản đầu vào giữ nguyên tại gốc |
| data/staging, data/processed | Dữ liệu trung gian và kết quả làm sạch cục bộ |
| scripts, tests | Mã kiểm tra, xử lý và kiểm thử |
| sql/staging, sql/warehouse | SQL cho vùng tiếp nhận và kho dữ liệu |
| etl, olap, powerbi | Dự án tích hợp, mô hình phân tích và báo cáo |
| docs, reports | Kế hoạch, quyết định và kết quả đối soát |

Xem [lộ trình](docs/lo-trinh.md), [môi trường và tiêu chí nghiệm thu](docs/P00.md) và [12 câu hỏi nghiệp vụ, công thức và số liệu đối soát P01](docs/P01.md).

## P02 • Khảo sát bản dữ liệu nhận được

[Kết quả, giới hạn và đề xuất cho ETL](docs/P02.md) · [Từ điển MySQL](docs/P02-dictionary.md) · [Thống kê JSON](reports/P02.json)

Từ thư mục gốc, dùng môi trường P00 với Python 3.12. Chạy lần lượt để tái tạo báo cáo, đối soát độc lập và kiểm tra ngoại lệ. Hai bước đầu quét toàn bộ tệp và cần đủ bộ nhớ cho bảng đếm. Không cần kết nối MySQL.

```powershell
.\.venv\Scripts\python.exe scripts/profile_p02.py
.\.venv\Scripts\python.exe scripts/verify_p02.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Chỉ chạy trên bản khớp SHA-256 của P00. Báo cáo lưu thống kê tổng hợp. Nguồn phát hành và độ phủ 2011 chưa xác minh.

## P03 • Làm sạch có thể đối soát

[Quy tắc và kết quả](docs/P03.md) · [Báo cáo theo cột và năm](reports/P03.json)

Chạy lần lượt từ thư mục gốc với môi trường P00, Vehicle.csv và reports/P02.json. Cần đủ RAM để đếm nhóm trùng trên toàn lô và dung lượng cho tệp tạm khoảng 291 MB.

```powershell
.\.venv\Scripts\python.exe scripts/clean_p03.py
.\.venv\Scripts\python.exe scripts/verify_p03.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tệp `data/processed/Vehicle_clean.csv` chỉ lưu cục bộ. Kiểm chứng so từng trường với bản gốc, đối chiếu lý do thiếu, cờ chất lượng và 12 KPI. Đọc CSV với `dtype=str, na_filter=False` để bảo toàn None.

## P04 • Mô hình chiều

[Sơ đồ, khóa và cách tính BQ01–BQ12](docs/P04.md) · [Kết quả kiểm chứng](reports/P04.json)

Sơ đồ hình sao gồm `Fact_Vehicle_Involvement` và bảy bảng chiều. Sau P03, chạy từ thư mục gốc với CSV sạch và các báo cáo P02–P04. Chương trình dựng và nối các bảng trong RAM, không cần kết nối MySQL.

```powershell
.\.venv\Scripts\python.exe scripts/verify_p04.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Kết quả mong đợi gồm 1.048.575 lượt sau khi nối, khớp cả 35 cột P03 và 12 mốc P01. Lệnh mặc định kiểm tra báo cáo đã lưu. Để tạo lại `reports/P04.json` sau khi đối soát, chạy `.\.venv\Scripts\python.exe scripts/verify_p04.py --write-report`.

## P05 • Triển khai MySQL

[Thiết kế vật lý và cách chạy SQL](docs/P05.md) · [Báo cáo kiểm thử](reports/P05.json)

Máy phát triển đã có một bảng staging, bảy chiều và một bảng fact. Chạy [04_check.sql](sql/04_check.sql) trong Workbench để kiểm tra. Trước P06, mỗi chiều có một hàng khóa 0, staging và fact đều trống.

Để thử lại từ đầu, chạy các lệnh sau trên Windows với MySQL Server 8.4 đã cài. Chương trình kiểm chứng tạo phiên MySQL tạm riêng, giữ nguyên dịch vụ ở cổng 3306.

```powershell
.\.venv\Scripts\python.exe scripts/verify_p05.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## P06 • ETL

Đã nghiệm thu trên MySQL 8.4.13 tại cổng 3306. [Báo cáo P06](reports/P06.json) ghi nhận 1.048.575 lượt, lần nạp thứ hai thêm 0 dòng ở cả chín bảng và 12/12 KPI khớp nguồn.

[Thiết lập tài khoản, chạy hai lần và kiểm tra phục hồi](docs/P06.md) · [Truy vấn nối kho](sql/06_reconcile.sql)

Kiểm tra toàn lô ngoại tuyến bằng `.\.venv\Scripts\python.exe -m etl --dry-run`. Khi đã cấu hình login-path `projectgroup14-etl`, chạy `.\.venv\Scripts\python.exe -m etl --accept` để nạp hai lần vào MySQL84, kiểm tra lần hai thêm 0 dòng và đối soát trong phiên chỉ đọc. Báo cáo `P06.json` dành cho máy chủ thật, `P06-sandbox.json` dành cho phiên kiểm thử tạm.

## P07 • OLAP

[Hướng dẫn lọc và phân cấp](docs/P07.md) · [Truy vấn ROLAP](olap/p07.sql) · [Kết quả MySQL 3306](reports/P07.json)

Chạy `.\.venv\Scripts\python.exe scripts/verify_p07.py` để so BQ01–BQ12 với `Vehicle.csv`. Trên toàn kho, 24.711 dòng kết quả khớp dữ liệu nguồn, gồm chi tiết từng mẫu xe trong phạm vi hãng.

## P08 • Dashboard Power BI Desktop

[Hướng dẫn ba trang](docs/P08.md) · [Dự án nguồn](powerbi/Traffic.pbip) · [Đối soát DAX](reports/P08.json)

Chạy `.\.venv\Scripts\python.exe scripts/refresh_p08.py` để lấy dữ liệu MySQL, mở `data/processed/P08/Traffic.pbip` và chọn **Refresh**. Giữ báo cáo mở rồi chạy `.\.venv\Scripts\python.exe scripts/verify_p08.py` để đối chiếu 12 KPI với P07.

## P09 • Testing & Validation

[Phạm vi và kết quả kiểm thử](docs/P09.md) · [Kết quả của từng KPI](reports/P09.json)

Giữ Traffic mở sau khi Refresh. Chạy `.\.venv\Scripts\python.exe scripts/test_p09_keys.py` để so lượt theo từng khóa chiều, sau đó chạy `.\.venv\Scripts\python.exe scripts/verify_p09.py` để kiểm tra từ CSV qua MySQL đến DAX. Chương trình dùng năm bộ lọc, so cả tử số, mẫu số và tỷ lệ trước khi làm tròn.
