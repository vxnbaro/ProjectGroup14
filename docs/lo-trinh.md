Với file `Vehicle.csv` hiện có, chúng ta sẽ triển khai theo quy trình của một **đồ án Kho dữ liệu (Data Warehouse)**, từ khảo sát dữ liệu đến xây dựng báo cáo phân tích.

# 1. Xác định đề tài

**Tên đề tài đề xuất:** Xây dựng kho dữ liệu và phân tích các yếu tố liên quan đến tai nạn giao thông đường bộ.

**Dữ liệu đầu vào:**

- 1.048.575 bản ghi.
- 24 thuộc tính.
- Giai đoạn 2004–2011.
- Nguồn dữ liệu hiện có là `Vehicle.csv`.

# 2. Lộ trình triển khai dự án

| Giai đoạn | Công việc | Sản phẩm đầu ra | Trạng thái |
|---|---|---|---|
| P00 | Khởi tạo dự án | Cấu trúc thư mục, môi trường | ✅ |
| P01 | Business Understanding | [Phân tích yêu cầu nghiệp vụ](P01.md) | ✅ |
| P02 | Data Understanding | [Từ điển, profiling và giới hạn nguồn](P02.md) | ✅ |
| P03 | Data Cleaning | [Dữ liệu sạch và đối soát](P03.md) | ✅ |
| P04 | Dimensional Modeling | [Star Schema, bảng fact và bảy chiều](P04.md) | ✅ |
| P05 | Data Warehouse Implementation | [Schema MySQL, bảng, khóa và ràng buộc](P05.md) | ✅ |
| P06 | ETL | [Trích xuất, biến đổi, nạp và đối soát](P06.md) | ✅ |
| P07 | OLAP | [Truy vấn tổng hợp, measures và phân cấp](P07.md) | ✅ |
| P08 | Data Visualization | [Dashboard Power BI Desktop](P08.md) | ✅ |
| P09 | Testing & Validation | [Kiểm thử và đối soát dữ liệu](P09.md) | ✅ |
| P10 | Documentation | Báo cáo, slide, hướng dẫn demo | ⬜ |

# 3. Kiến trúc hệ thống đề xuất

```mermaid
flowchart TD
    A["Vehicle.csv"] --> B["Extract"]
    B --> C["MySQL Staging"]
    C --> D["Transform & Data Cleaning"]
    D --> E["Load"]
    E --> F["MySQL Data Warehouse"]
    F --> G["ROLAP trên MySQL"]
    G --> H["Power BI Dashboard"]
    F --> I["SQL Analysis"]
```

## Công nghệ đề xuất

| Thành phần | Công nghệ |
|---|---|
| Nguồn dữ liệu | CSV |
| Khảo sát dữ liệu | Python, Pandas |
| Database | MySQL Community Server 8.4 |
| Quản trị database | MySQL Workbench |
| ETL | Python, Pandas và SQL |
| OLAP | ROLAP trên MySQL và mô hình Power BI |
| Visualization | Power BI Desktop |
| Quản lý mã nguồn | Git, GitHub |
| IDE | Visual Studio, VS Code |

Nhóm dùng MySQL cho vùng staging và kho dữ liệu. Python cho ETL và ROLAP cho phân tích là phương án đề xuất. Nếu đề bài yêu cầu cube đa chiều riêng, cần đối chiếu trước P07.

# 4. Các câu hỏi nghiệp vụ có thể khai thác

| ID | Câu hỏi nghiệp vụ |
|---|---|
| BQ01 | Số lượt phương tiện liên quan đến tai nạn thay đổi như thế nào qua từng năm? |
| BQ02 | Nhóm tuổi tài xế nào có nhiều lượt phương tiện liên quan đến tai nạn nhất? |
| BQ03 | Phân bố theo giới tính tài xế như thế nào? |
| BQ04 | Loại phương tiện nào xuất hiện nhiều nhất trong dữ liệu tai nạn? |
| BQ05 | Hãng xe nào xuất hiện nhiều nhất? |
| BQ06 | Tuổi phương tiện phân bố như thế nào trong các vụ tai nạn? |
| BQ07 | Dung tích động cơ có mối liên hệ như thế nào với tình trạng trượt xe? |
| BQ08 | Thao tác lái xe nào thường xuất hiện khi xảy ra va chạm? |
| BQ09 | Vị trí va chạm đầu tiên phổ biến nhất là gì? |
| BQ10 | Tình trạng trượt và lật xe phân bố như thế nào theo loại phương tiện? |
| BQ11 | Mục đích chuyến đi phân bố như thế nào theo nhóm tuổi? |
| BQ12 | Vị trí tại nút giao có liên hệ như thế nào với thao tác lái xe? |

# 5. Mô hình Star Schema tại P04

```mermaid
flowchart TD
    D1["Dim_Year"] --> F["Fact_Vehicle_Involvement"]
    D2["Dim_Driver"] --> F
    D3["Dim_Vehicle"] --> F
    D4["Dim_Journey"] --> F
    D5["Dim_Collision"] --> F
    D6["Dim_Manoeuvre"] --> F
    D7["Dim_Junction"] --> F
```

| Bảng | Chức năng |
|---|---|
| Fact_Vehicle_Involvement | Một lượt phương tiện theo lô và ID, gồm tuổi xe tại lần ghi nhận |
| Dim_Year | Năm |
| Dim_Driver | Đặc điểm tài xế |
| Dim_Vehicle | Đặc điểm phương tiện |
| Dim_Journey | Mục đích chuyến đi |
| Dim_Collision | Đặc điểm va chạm |
| Dim_Manoeuvre | Thao tác điều khiển phương tiện |
| Dim_Junction | Vị trí tại nút giao và mã làn hạn chế |

Xem [sơ đồ khóa, thành viên chưa biết và phép tổng hợp](P04.md). Sau khi nối bảy chiều, [kiểm chứng P04](../reports/P04.json) ghi nhận đủ 1.048.575 lượt và khớp 12 mốc nghiệp vụ.

# 6. Giới hạn khi phân tích

Dữ liệu hiện tại có một số giới hạn quan trọng.

| Dữ liệu | Hiện trạng |
|---|---|
| Mã định danh vụ tai nạn | Chưa xác định được |
| Ngày, tháng, giờ | Chỉ có năm |
| Vị trí địa lý xảy ra tai nạn | Chưa có |
| Điều kiện thời tiết | Chưa có |
| Mức độ nghiêm trọng | Chưa có |
| Số người thương vong | Chưa có |
| Thông tin phương tiện | Có |
| Thông tin tài xế | Có |
| Thông tin va chạm | Có |

**Đặc biệt:** 1.048.575 bản ghi chưa thể được hiểu là 1.048.575 vụ tai nạn. Một vụ tai nạn có thể liên quan đến nhiều phương tiện.

P04 giới hạn phép đếm ở lượt phương tiện. Muốn bổ sung chỉ số theo vụ, cần xác minh khóa vụ và quan hệ với từng lượt.

# 7. Công việc cần làm ngay

Đã nghiệm thu P09. [Kết quả toàn tuyến](../reports/P09.json) ghi nhận đủ 12 KPI khớp giữa CSV, MySQL và Power BI Desktop. P10 chưa triển khai.

### P00 — Project Initialization

[Xem kết quả kiểm tra và tiêu chí nghiệm thu](P00.md)

- [x] Kiểm tra các phần mềm đã cài trên máy.
- [x] Kiểm tra môi trường MySQL, MySQL Workbench và Power BI.
- [x] Khởi tạo cấu trúc thư mục dự án.
- [x] Khởi tạo Git và `.gitignore`.
- [x] Bảo toàn dữ liệu gốc.
- [x] Xây dựng README.md.
- [x] Xây dựng kế hoạch triển khai và tiêu chí nghiệm thu.

### P01 — Business Understanding

[Xem yêu cầu và mốc đối soát BQ01–BQ12](P01.md)

- [x] Xác định bài toán.
- [x] Xác định mục tiêu.
- [x] Xác định đối tượng sử dụng.
- [x] Xác định phạm vi.
- [x] Xác định câu hỏi nghiệp vụ.
- [x] Xác định KPI và công thức tính.

### P02 — Data Understanding

[Báo cáo](P02.md) · [Từ điển](P02-dictionary.md) · [Số liệu](../reports/P02.json)

- [x] Kiểm tra nguồn gốc. Xác nhận kênh nhận, chưa xác định bản phát hành gốc.
- [x] Kiểm tra độ đầy đủ. Xác nhận cấu trúc bản nhận, chưa có tổng đối chứng từng năm.
- [x] Xây dựng Data Dictionary cho 24 cột.
- [x] Kiểm tra Missing Values.
- [x] Kiểm tra Duplicate Values.
- [x] Kiểm tra Outliers.
- [x] Kiểm tra tính nhất quán.
- [x] Xác định Grain của dữ liệu.
- [x] Xây dựng báo cáo chất lượng dữ liệu.

### P03 — Data Cleaning

[Quy tắc và nghiệm thu](P03.md) · [Báo cáo](../reports/P03.json)

- [x] Chuẩn hóa tên cột, số nguyên và lý do thiếu.
- [x] Gắn cờ trùng, ngoại lệ, loại xe chưa ánh xạ và mục đích chưa rõ.
- [x] Xuất tệp sạch cục bộ và thống kê tác động theo quy tắc.
- [x] Đối soát nguồn, số dòng giữ và loại, từng trường, 12 KPI và khả năng chạy lại.

### P04 — Dimensional Modeling

[Mô hình và nghiệm thu](P04.md) · [Báo cáo](../reports/P04.json)

- [x] Chốt grain một lượt phương tiện và khóa ghép theo lô nguồn, ID.
- [x] Mô tả bảy chiều, khóa chính, khóa ngoại, quan hệ và thành viên chưa biết.
- [x] Ánh xạ đủ 35 trường P03 và quy định cách tổng hợp cho BQ01–BQ12.
- [x] Kiểm chứng quan hệ, số lượt và các mốc P01 sau khi nối trên toàn lô.

### P05 — Data Warehouse Implementation

[Hướng dẫn triển khai](P05.md) · [Kiểm tra chỉ đọc](../sql/04_check.sql) · [Báo cáo](../reports/P05.json)

- [x] Xác minh kết nối Workbench, phiên bản, tài khoản và quyền tạo schema.
- [x] Tạo hai schema từ đầu, một bảng staging, bảy bảng chiều và một bảng fact.
- [x] Đặt khóa, chỉ mục và ràng buộc, gồm tính duy nhất của tổ hợp có NULL.
- [x] Khởi tạo bảy thành viên chưa biết và thử chạy lại.
- [x] Thử dữ liệu hợp lệ, 54 ca sai và đối chiếu trạng thái sau hoàn tác.

### P06 — ETL

[Hướng dẫn vận hành](P06.md) · [Tài khoản ETL](../sql/05_etl_account.sql)

- [x] Đối chiếu nguồn, staging và dữ liệu sạch theo từng dòng.
- [x] Nạp bảy chiều và bảng fact, kiểm tra khôi phục sau gián đoạn.
- [x] Chạy lại toàn lô trên MySQL tạm, đối chiếu 12 mốc nghiệp vụ.
- [x] Nạp hai lần và kiểm chứng độc lập ở cổng 3306, lưu báo cáo P06.

### P07 — OLAP

[Hướng dẫn phân tích](P07.md) · [SQL](../olap/p07.sql) · [Nghiệm thu](../reports/P07.json)

- [x] Triển khai ROLAP với số lượt, mẫu số, tỷ trọng, xếp hạng và chênh lệch năm.
- [x] So tổng và tám năm với staging, kiểm tra phân cấp hãng và mẫu xe.
- [x] Đối soát 12 KPI với CSV trên MySQL thật và thử năm kịch bản lọc.

### P08 — Data Visualization

[Dashboard và hướng dẫn](P08.md) · [Mô hình Power BI](../powerbi/Traffic.pbip) · [Nghiệm thu](../reports/P08.json)

- [x] Xây ba trang báo cáo, 12 biểu đồ và bảng phân tích, bộ lọc và thẻ tổng.
- [x] Kiểm tra Refresh từ bản xuất MySQL và thử bộ lọc trên Power BI Desktop.
- [x] Đối soát 929 nhóm, 12 mốc KPI và năm kịch bản lọc với P07.

### P09 — Testing & Validation

[Kết quả và giải trình](P09.md) · [Chương trình kiểm chứng](../scripts/verify_p09.py) · [Báo cáo](../reports/P09.json)

- [x] Kiểm tra từng dòng từ nguồn đến kho và số lượt theo từng khóa của bảy chiều trên Desktop.
- [x] So 12 KPI, năm kịch bản lọc và các tổng tỷ trọng trước làm tròn.
- [x] Chạy kiểm thử hồi quy, lưu bằng chứng và giải thích các mẫu số khác nhau.

---

Khi có rubric của giảng viên, đối chiếu với phạm vi P01, thiết kế P04 và yêu cầu OLAP.
