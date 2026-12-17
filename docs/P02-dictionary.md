# P02 • Từ điển 24 thuộc tính

Tên và thứ tự khớp tiêu đề Vehicle.csv. CSV chứa chuỗi, cột “Dạng” mô tả cách viết quan sát được. **n.0** là số nguyên viết có đuôi .0, **n** là chữ số nguyên, **nhãn** là văn bản. Dấu — nghĩa là không có đơn vị vật lý. D là số giá trị phân biệt, gồm cả rỗng và nhãn thiếu. Hai số T/M lần lượt là số ô rỗng và số nhãn `Data missing or out of range`. [Bảng tần suất](../reports/P02.json) lưu miền chính xác theo tên trường tại `columns → frequencies`, kể cả chuỗi rỗng. ID được biểu diễn bằng quy luật dãy đã kiểm chứng.

Kiểu và NULL dưới đây là đề xuất cho lớp đã chuyển kiểu trong MySQL 8.4. Staging cần giữ chuỗi gốc với utf8mb4 và đối chiếu phân biệt hoa thường. Cho phép NULL khi T/M khác 0, kèm trạng thái phân biệt hai nguyên nhân. Các trường bắt buộc nếu bất ngờ thiếu phải chuyển qua kiểm tra trước khi nạp. Độ dài VARCHAR có phần dự phòng. Miền quan sát chỉ dùng để cảnh báo khi nhận lô mới. Không ép danh mục thành ENUM hay tự đặt nghĩa cho mã.

| # | Tên cột | Ý nghĩa nghiệp vụ | Dạng | Đơn vị | MySQL | NULL | D | T/M | Miền quan sát và điều kiện đề xuất |
|---|---|---|---|---|---|---|---:|---|---|
| 1 | ID | Định danh dòng trong bản nhận | chuỗi | — | VARCHAR(32) | Không | 1048575 | 0/0 | A-1 đến A-1048575, duy nhất theo lô, kiểm tra ^A-[1-9][0-9]*$ |
| 2 | Age_Band_of_Driver | Nhóm tuổi người lái | nhãn | năm tuổi | VARCHAR(24) | Không | 8 | 0/0 | 16–20, 21–25, 26–35, 36–45, 46–55, 56–65, 66–75, Over 75. Giữ nhãn và thứ tự |
| 3 | Age_of_Vehicle | Tuổi xe theo trường nguồn | n.0 | năm | SMALLINT UNSIGNED | Không | 77 | 0/0 | 1–95, nguyên ≥ 0. Xác minh tuổi cao trước khi phân nhóm |
| 4 | Driver_Home_Area_Type | Loại khu vực cư trú người lái | nhãn | — | VARCHAR(32) | Không | 3 | 0/0 | Urban area, Rural, Small town. Không dùng làm nơi va chạm |
| 5 | Driver_IMD_Decile | Nhóm thập phân vị IMD gắn với người lái, chưa rõ thang cụ thể | n.0 | bậc | TINYINT UNSIGNED | Có | 11 | 270659/0 | 1–10, kiểm tra BETWEEN 1 AND 10, chưa gán chiều thứ hạng |
| 6 | Engine_Capacity_.CC. | Dung tích động cơ | n.0 | cm³ | INT UNSIGNED | Có | 2182 | 94129/0 | 1–96000, kiểm tra > 0, không dùng SMALLINT vì vượt 65535 |
| 7 | Hit_Object_in_Carriageway | Đối tượng va phải trên phần đường xe chạy | nhãn | — | VARCHAR(64) | Có | 13 | 0/32 | 12 nhãn gồm None, Kerb, Parked vehicle… Giữ None |
| 8 | Hit_Object_off_Carriageway | Đối tượng hoặc tình huống ngoài phần đường xe chạy | nhãn | — | VARCHAR(64) | Có | 13 | 0/21 | 12 nhãn gồm None, Tree, Entered ditch… Dùng miền riêng với cột 7 |
| 9 | Journey_Purpose_of_Driver | Mục đích chuyến đi theo người lái | nhãn | — | VARCHAR(64) | Có | 8 | 0/133520 | 7 nhãn ngoài M. Tách Other, Not known và Other/Not known (2005-10) |
| 10 | Junction_Location | Vị trí tương đối với nút giao | nhãn | — | VARCHAR(96) | Không | 9 | 0/0 | Gồm Entering roundabout và ngoài vùng nút giao. Giữ cả 9 nhãn |
| 11 | make | Hãng xe ghi nhận | nhãn | — | VARCHAR(64) | Không | 454 | 0/0 | Dài tối đa 20 ký tự, khác rỗng. Đối chiếu với model |
| 12 | model | Tên hoặc mã mẫu xe | nhãn | — | VARCHAR(96) | Có | 23268 | 154415/0 | 23267 tên dài tối đa 27 ký tự. Không đặt UNIQUE riêng |
| 13 | Propulsion_Code | Nhãn nguồn động lực hoặc nhiên liệu | nhãn | — | VARCHAR(48) | Có | 11 | 77778/0 | 10 nhãn gồm Petrol, Heavy oil, Electric… Giữ nguyên nhãn gốc |
| 14 | Sex_of_Driver | Giới tính người lái được ghi nhận | nhãn | — | VARCHAR(24) | Không | 2 | 0/0 | Male, Female trong lô này. Báo nhãn mới |
| 15 | Skidding_and_Overturning | Tình trạng trượt, gập hoặc lật | nhãn | — | VARCHAR(64) | Có | 7 | 0/38 | 6 nhãn hợp lệ theo P01. None hợp lệ, trạng thái kết hợp tính một lượt |
| 16 | Towing_and_Articulation | Tình trạng kéo hoặc khớp nối | nhãn | — | VARCHAR(64) | Có | 7 | 0/37 | 6 nhãn gồm No tow/articulation, Caravan… Không quy về nhị phân |
| 17 | Vehicle_Leaving_Carriageway | Tình trạng và hướng rời phần đường | nhãn | — | VARCHAR(64) | Có | 10 | 0/39 | 9 nhãn gồm Did not leave carriageway, Nearside, Offside… Không tự sửa viết tắt |
| 18 | Vehicle_Location.Restricted_Lane | Mã vị trí xe liên quan làn hạn chế | n.0 | mã | TINYINT UNSIGNED | Có | 11 | 205/0 | 0–9, giữ 0, chờ bảng mã |
| 19 | Vehicle_Manoeuvre | Thao tác hoặc trạng thái di chuyển | nhãn | — | VARCHAR(64) | Có | 19 | 0/250 | 18 nhãn gồm Parked, Going ahead other… Giữ xe đỗ |
| 20 | Vehicle_Reference | Số tham chiếu phương tiện, phạm vi chưa xác nhận | n | mã | SMALLINT UNSIGNED | Không | 33 | 0/0 | 33 số thuộc 1–51, > 0, được lặp |
| 21 | Vehicle_Type | Nhãn hoặc mã loại xe | hỗn hợp | — | VARCHAR(64) | Có | 20 | 0/7 | 16 tên và 3 mã 106, 108, 109. Giữ dạng chuỗi, tra cứu theo năm |
| 22 | Was_Vehicle_Left_Hand_Drive | Xe có tay lái bên trái theo hồ sơ | nhãn | — | VARCHAR(8) | Có | 3 | 0/125849 | Chỉ Yes, No sau khi tách M. Thiếu không đồng nghĩa No |
| 23 | X1st_Point_of_Impact | Vị trí va chạm đầu tiên trên xe | nhãn | — | VARCHAR(32) | Có | 6 | 0/1298 | Front, Back, Nearside, Offside, Did not impact. Tách trường hợp không va chạm |
| 24 | Year | Năm ghi nhận | n | năm | SMALLINT UNSIGNED | Không | 8 | 0/0 | 2004–2011, 4 chữ số, kiểm tra theo phạm vi lô |

Khi viết SQL phải bao tên có dấu chấm bằng dấu backtick hoặc đặt bí danh rõ ràng như `engine_cc`, `restricted_lane_code`. Chỉ chuyển n.0 sau khi xác nhận phần lẻ bằng 0 và miền số phù hợp. Ràng buộc độ dài áp dụng sau tách M, đặc biệt cho cột 22.
