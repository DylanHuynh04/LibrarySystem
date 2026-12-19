# Tài liệu Bàn giao & Hướng dẫn làm việc Tuần tiếp theo

Tài liệu này hướng dẫn các thành viên **Dev, Tester, PM** sau khi **`git clone`** repository này về máy để tiếp tục hoàn thiện giai đoạn kiểm thử (`pytest`) và nghiệm thu.

---

## 0. Quy trình bắt buộc cho người tiếp nhận sau khi `git clone`

```mermaid
flowchart LR
    C["git clone & python run.py"] --> CG["codegraph init -y .<br/>codegraph status / cycles"]
    CG --> T["Chạy pytest tester -v<br/>(T0.1: đồng bộ 22/22)"]
    T --> FIX["Vá COR-1..COR-5 (T0.2)<br/>& StrEnum (T0.3)"]
    FIX --> V2["Nâng cấp v2.0 tuần tự<br/>T1.1 -> T9.4 (AI_DEV_TASKS.md)"]
    V2 --> PR["Gate: cycles == 0 + pytest xanh<br/>+ docs/TEST_REPORT.md -> Push"]
```

```bash
# 1. Clone repo về máy và chạy thử ứng dụng
git clone https://github.com/DylanHuynh04/LibrarySystem.git
cd LibrarySystem
python run.py
```

Sau khi chạy ổn định trên máy:
1. **Tạo thư mục `tests/`** ở thư mục gốc (`LibrarySystem/tests/`) để viết các file kiểm thử tự động `.py` bằng `pytest` (gợi ý chia theo module: `conftest.py`, `test_fine_calculator.py`, `test_auth.py`, `test_catalog_search.py`, `test_borrow_return.py`, `test_reservations.py`, `test_transfers_ill.py`).
2. **Chạy kiểm thử**: `pytest -v` và kiểm tra toàn bộ các ca biên, phân quyền chi nhánh, đồng thời, giả lập `app.clock.set_mock_now(...)`.
3. **Ghi lại tài liệu kiểm thử vào thư mục `docs/`**: Tạo file báo cáo kết quả kiểm thử (ví dụ: `docs/TEST_REPORT.md`) ghi rõ các test case đã kiểm, kết quả Pass/Fail, ngày giờ chạy, lỗi phát hiện/đã sửa và đối chiếu ma trận truy vết `F1–F6`, `CR-1`, `CR-2`.
4. **Đẩy kết quả lên GitHub**: Commit cả thư mục `tests/` và file báo cáo trong `docs/` lên nhánh `main` (hoặc nhánh làm việc của tuần).

---

## 1. Trạng thái hiện tại (Đã hoàn thành)
- Toàn bộ mã nguồn Python 3.11 + FastAPI + SQLAlchemy + SQLite + Jinja2 đã được xây dựng theo kiến trúc 3 tầng trong `app/`.
- Đã tách biệt toàn bộ tài liệu yêu cầu/thiết kế vào thư mục `docs/`.
- Đã bổ sung chú thích tiếng Việt chi tiết trên đầu mỗi file và từng hàm/module.
- Đã có sẵn `seed.py` để khởi tạo nhanh dữ liệu chuẩn (`SV01`–`SV05`, `GV01`–`GV03`, `TT10`, `TT03`, `TTNB`, `KHO01`, `KT01`, `ADMIN`, 3 chi nhánh + ĐH ABC).
- **Chưa viết bộ kiểm thử tự động `tests/`** (theo đúng phạm vi buổi làm việc hiện tại).

---

## 2. Việc cần làm trong Tuần tiếp theo

### A. Dành cho Tester (Viết & chạy `pytest` trong thư mục `tests/`)
1. Tạo thư mục `tests/` với `conftest.py` (dùng SQLite in-memory hoặc file test riêng + gọi `app.clock.set_mock_now()` để giả lập ngày).
2. Viết unit test độc lập cho `FineCalculator.calculate(...)` (các ca biên trong `docs/Bốn cuốn sách(2).docx`):
   - Sinh viên đúng hạn → `0đ`
   - Sinh viên trễ 1 ngày mở cửa → `2.000đ` + trừ 5 điểm rèn luyện (`REN_LUYEN`)
   - Sinh viên trễ 100 ngày → `200.000đ` (chạm trần)
   - Sinh viên trễ 101 / 365 ngày → vẫn `200.000đ`
   - Giảng viên trễ 10 ngày → `0đ` + ghi vi phạm trừ 5 điểm thi đua (`THI_DUA`)
   - Hạn trả thứ Tư, thứ Năm & thứ Sáu nghỉ lễ, trả thứ Bảy → chỉ tính 1 ngày trễ (`2.000đ`)
3. Viết integration test cho các luồng chính:
   - **F1 Tìm kiếm**: tìm không dấu `"lap trinh"`, ISBN có/không gạch ngang.
   - **F2 Giữ chỗ**: chặn đặt khi sách `ON_LOAN`, hàng đợi FIFO, hết hạn 3 ngày qua `set_mock_now()`, công tắc ưu tiên GV (`lecturer_priority_enabled`).
   - **F3 Mượn & Gia hạn**: giới hạn 4 cuốn (SV) / 20 cuốn (GV), SV không gia hạn được, GV gia hạn 1 lần +4 tháng, chặn gia hạn khi có người chờ.
   - **F4 Trả khác chi nhánh & Offline**: trả chi nhánh B → `IN_TRANSIT` về A hoặc giữ cho người chờ tại B; nhập bù biên bản mất mạng bắt buộc ngày hợp lệ và ghi chú.
   - **Phân quyền API**: Thủ thư `TT03` không thể checkout hoặc thao tác dữ liệu của `CN10`.

### B. Dành cho Dev (Hỗ trợ chạy & tối ưu)
1. Cài đặt môi trường từ `requirements.txt`, chạy `python seed.py` và `uvicorn app.main:app --reload` để kiểm tra giao diện thực tế.
2. Nếu cần test hiệu năng tìm kiếm `< 1 giây` với dữ liệu lớn (50.000 đầu sách / 200.000 bản), viết thêm script mở rộng trong `seed_large.py` (không làm chậm `seed.py` mặc định).
3. Sửa các lỗi phát sinh (nếu có) từ báo cáo lỗi của Tester.

### C. Dành cho PM (Nghiệm thu & UAT)
1. Đối chiếu kết quả chạy test với bảng truy vết F1–F6, CR-1, CR-2 trong `docs/Bốn cuốn sách(2).docx`.
2. Chuẩn bị kịch bản demo UAT cho Customer theo các tài khoản mẫu trong `README.md`.

