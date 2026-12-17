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
| P03 | Data Cleaning | Dữ liệu được làm sạch | ⬜ |
| P04 | Dimensional Modeling | Star Schema, Fact, Dimension | ⬜ |
| P05 | Data Warehouse Implementation | Database, bảng, khóa, ràng buộc | ⬜ |
| P06 | ETL | Quy trình trích xuất, biến đổi và nạp dữ liệu | ⬜ |
| P07 | OLAP | Truy vấn tổng hợp, measures và phân cấp | ⬜ |
| P08 | Data Visualization | Dashboard Power BI | ⬜ |
| P09 | Testing & Validation | Kiểm thử và đối soát dữ liệu | ⬜ |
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

# 5. Mô hình Star Schema dự kiến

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
| Fact_Vehicle_Involvement | Lưu sự kiện phương tiện liên quan đến tai nạn |
| Dim_Year | Năm |
| Dim_Driver | Đặc điểm tài xế |
| Dim_Vehicle | Đặc điểm phương tiện |
| Dim_Journey | Mục đích chuyến đi |
| Dim_Collision | Đặc điểm va chạm |
| Dim_Manoeuvre | Thao tác điều khiển phương tiện |
| Dim_Junction | Vị trí tại nút giao |

Đây là thiết kế sơ bộ, sẽ được chuẩn hóa và kiểm chứng tại P04.

# 6. Những hạn chế cần giải quyết trước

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

Chúng ta cần xác minh điều này trước khi thiết kế Fact Table và các chỉ số thống kê.

# 7. Công việc cần làm ngay

Đã hoàn thành khảo sát P02. Các giới hạn nguồn được ghi trong báo cáo. P03 chưa triển khai.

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

---

Khi có rubric của giảng viên, đối chiếu với phạm vi P01 và yêu cầu OLAP trước khi chốt thiết kế.
