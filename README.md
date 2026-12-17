# ProjectGroup14 • Kho dữ liệu giao thông

Dự án CheckData khảo sát phương tiện và người lái trong dữ liệu tai nạn giai đoạn 2004–2011. Đơn vị đếm tạm thời là dòng phương tiện. Chưa có khóa xác nhận số vụ tai nạn riêng biệt.

## MySQL

Vùng staging và kho dữ liệu dùng MySQL 8.4. Máy phát triển chạy MySQL84 tại `127.0.0.1:3306`. P00 kiểm tra dịch vụ và phiên bản. Kiểm tra CSV chạy độc lập với MySQL.

Khi có tài khoản dự án ở P05, kết nối bằng MySQL Workbench và kiểm tra phiên bản, cổng và tài khoản được xác thực bằng truy vấn chỉ đọc sau.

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

Chỉ chạy trên bản khớp SHA-256 của P00. Báo cáo lưu thống kê tổng hợp. Nguồn phát hành và độ phủ 2011 chưa xác minh. Chưa thực hiện P03.
