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

Xem [lộ trình](docs/lo-trinh.md), [môi trường và tiêu chí nghiệm thu](docs/P00.md) và [12 câu hỏi nghiệp vụ, công thức và số liệu đối soát P01](docs/P01.md). Bước tiếp theo là P02, xác minh nguồn, độ phủ và chất lượng của 24 cột.
