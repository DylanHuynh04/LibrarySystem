# Báo cáo Kiểm thử Hệ thống — `LibrarySystem` (Vai trò Tester)

> **Dự án:** Hệ thống Quản lý Thư viện Đa cơ sở (`LibrarySystem` — Nhóm *Bốn Cuốn Sách*)  
> **Nguồn yêu cầu đối chiếu:** `docs/Bốn cuốn sách(2).docx` (Ma trận truy vết `F1–F6`, `CR-1`, `CR-2`), `docs/AI_DEV_TASKS.md`, `README.md`, `docs/DESIGN.md`, `docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md`  
> **Phạm vi kiểm thử:** Bộ kiểm thử tự động mới tại thư mục `tests/` kiểm tra ứng dụng `app/` (v1.0 — 3 chi nhánh `CN10`, `CN03`, `CNNB` và đối tác `ĐH ABC`).  
> **Trạng thái sửa mã nguồn `app/`:** Không chỉnh sửa `app/` trong phiên kiểm thử này (46/46 test case đạt ngay lần chạy đầu).

---

## 1. Thông tin lần chạy & Môi trường

| Hạng mục | Giá trị |
| :--- | :--- |
| **Ngày giờ chạy** | `26/12/2026 09:14 (UTC+7)` |
| **Hệ điều hành** | `Windows-10-10.0.26300-SP0` |
| **Python** | `3.11.10` (`C:\Users\BAIMONE\Desktop\LBR\LibrarySystem\.venv\bin\python.exe`) |
| **pytest** | `8.3.5` (pluggy `1.7.0`, anyio `4.16.0`) |
| **SQLite** | `3.46.1` |
| **Cô lập dữ liệu kiểm thử** | File SQLite tạm riêng theo PID (`%TEMP%/library_system_tester_<pid>.db`), có chốt kiểm tra `assert` tuyệt đối không chạm vào `library.db` |
| **Giả lập thời gian** | `app.clock.set_mock_now()` / `app.clock.reset_clock()` |
| **Lệnh chạy** | `.\.venv\bin\pytest.exe tests -v` |
| **Tổng kết** | **46 passed, 0 failed, 1 warning** trong **32.66s** |

> **Cấu trúc bộ test `tests/` đã tạo:**
> - [conftest.py](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/tests/conftest.py)
> - [test_fine_calculator.py](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/tests/test_fine_calculator.py)
> - [test_auth.py](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/tests/test_auth.py)
> - [test_catalog_search.py](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/tests/test_catalog_search.py)
> - [test_borrow_return.py](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/tests/test_borrow_return.py)
> - [test_reservations.py](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/tests/test_reservations.py)
> - [test_transfers_ill.py](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/tests/test_transfers_ill.py)

---

## 2. Bảng chi tiết Test Case (46 mục thực thi)

| TC_ID | Requirement | Loại | Kết quả Pass/Fail |
| :--- | :--- | :--- | :---: |
| `TC_AU01` (`test_auth.py`) | `AU` | Security | Pass |
| `TC_AU02` (`test_auth.py`) | `AU` | Security | Pass |
| `TC_AU03` (`test_auth.py`) | `AU` | Security | Pass |
| `TC_AU04` (`test_auth.py`) | `AU` | Security | Pass |
| `TC_AU05` (`test_auth.py`) | `AU` | Functional | Pass |
| `TC_AU06` (`test_auth.py`) | `AU` | Security | Pass |
| `TC_AU07` (`test_auth.py`) | `F6`, `CO`, `COR-4` | Security / RBAC | Pass |
| `TC_AU08` (`test_auth.py`) | `AU`, `F6` | Security / RBAC | Pass |
| `TC_LN01` (`test_borrow_return.py`) | `F3`, `CO` | BVA | Pass |
| `TC_LN02` (`test_borrow_return.py`) | `F3`, `CO` | BVA | Pass |
| `TC_CO01` (`test_borrow_return.py`) | `CO`, `F5` | BVA | Pass |
| `TC_CO02` (`test_borrow_return.py`) | `CO` | Negative / Idempotency | Pass |
| `TC_LN03` (`test_borrow_return.py`) | `F3` | Security / UI | Pass |
| `TC_LN04` (`test_borrow_return.py`) | `F3` | Functional / BVA | Pass |
| `TC_LN05` (`test_borrow_return.py`) | `F3`, `F2` | Integration | Pass |
| `TC_RT01` (`test_borrow_return.py`) | `F4`, `F5` | Functional / Negative | Pass |
| `TC_RT02` (`test_borrow_return.py`) | `F4`, `F5`, `COR-1` | Regression | Pass |
| `TC_SE01` (`test_catalog_search.py`) | `F1` | Functional | Pass |
| `TC_SE02` (`test_catalog_search.py`) | `F1` | Functional | Pass |
| `TC_SE03` (`test_catalog_search.py`) | `F1` | Functional | Pass |
| `TC_SE04` (`test_catalog_search.py`) | `F1` | Integration | Pass |
| `TC_SE05` (`test_catalog_search.py`) | `F1`, `F6` | Functional | Pass |
| `TC_FN01` (`test_fine_calculator.py`) | `F5` | Unit | Pass |
| `TC_FN02` (`test_fine_calculator.py`) | `F5` | Unit | Pass |
| `TC_FN03[99-198000]` (`test_fine_calculator.py`) | `F5` | BVA | Pass |
| `TC_FN03[100-200000]` (`test_fine_calculator.py`) | `F5` | BVA | Pass |
| `TC_FN03[101-200000]` (`test_fine_calculator.py`) | `F5` | BVA | Pass |
| `TC_FN03[365-200000]` (`test_fine_calculator.py`) | `F5` | BVA | Pass |
| `TC_FN04` (`test_fine_calculator.py`) | `F5` | Unit | Pass |
| `TC_FN05` (`test_fine_calculator.py`) | `F5` | BVA | Pass |
| `TC_FN06` (`test_fine_calculator.py`) | `F5` | BVA | Pass |
| `TC_FN07` (`test_fine_calculator.py`) | `F5` | Unit | Pass |
| `TC_FN08` (`test_fine_calculator.py`) | `F5` | Integration | Pass |
| `TC_FN09` (`test_fine_calculator.py`) | `F5`, `COR-4` | Security / Integration | Pass |
| `TC_HD01` (`test_reservations.py`) | `F2` | Functional | Pass |
| `TC_HD02` (`test_reservations.py`) | `F2` | Negative | Pass |
| `TC_HD03` (`test_reservations.py`) | `F2` | Negative | Pass |
| `TC_HD04` (`test_reservations.py`) | `F2`, `CR-2` | Functional | Pass |
| `TC_HD05` (`test_reservations.py`) | `F2` | Time / BVA | Pass |
| `TC_HD06` (`test_reservations.py`) | `F2`, `CO` | Functional | Pass |
| `TC_TR01` (`test_transfers_ill.py`) | `F4` | Integration | Pass |
| `TC_TR02` (`test_transfers_ill.py`) | `F4`, `F2` | Integration | Pass |
| `TC_TR03` (`test_transfers_ill.py`) | `F4`, `COR-2` | Regression | Pass |
| `TC_TR04` (`test_transfers_ill.py`) | `F2`, `F4` | Integration | Pass |
| `TC_ILL01` (`test_transfers_ill.py`) | `CR-1`, `COR-5` | Integration | Pass |
| `TC_DSH01` (`test_transfers_ill.py`) | `F6`, `AUD`, `COR-3` | Integration | Pass |

---

## 3. Lỗi phát hiện & Lỗi đã sửa

### 3.1 Lỗi mới phát hiện trong lần chạy `tests/` này
- **Không phát hiện lỗi nghiệp vụ mới (0 Fail / 46 Passed).** Mã nguồn `app/` **không** bị chỉnh sửa trong phiên tạo và chạy bộ kiểm thử này.
- **Lưu ý cảnh báo kỹ thuật (không phải lỗi chức năng):**
  - `1 DeprecationWarning` từ thư viện ngoài `starlette/testclient.py:37` (`anyio.abc.BlockingPortal` đã lỗi thời, khuyến nghị dùng `anyio.from_thread.BlockingPortal`). Không ảnh hưởng logic ứng dụng.
- **Lưu ý hợp đồng HTTP trên form route (đã xác minh đúng thiết kế):**
  - Các route form trong `app/routers/circulation.py` và `admin.py` (như `POST /desk/checkout`, `POST /fines/{id}/pay`, `POST /copies/{id}/lost`, `POST /inventory/add`) bắt `BusinessError` rồi trả `303 Redirect` kèm `?err=<quote_plus(thông báo)>` thay vì HTTP `403` JSON trực tiếp; còn kiểm tra `require_roles(...)` trả HTTP `403` JSON trực tiếp. Dữ liệu CSDL được bảo toàn nguyên vẹn trong mọi trường hợp `TT03` thao tác chéo `CN10`.

### 3.2 Trạng thái các lỗi cũ `COR-1..COR-5` (đã sửa trước đó ở commit `0b68b84`)

| Mã lỗi | Mô tả ngắn | Trạng thái hiện tại trong `app/` | Kiểm chứng hồi quy trong `tests/` |
| :--- | :--- | :--- | :--- |
| **COR-1** | `BorrowService.return_book` dùng nhầm `closed_weekday` của chi nhánh sở hữu thay vì chi nhánh trả | **Đã sửa** — truy vấn `Branch` theo `librarian.branch_code` | `TC_RT02` — **Pass** |
| **COR-2** | `TransferService.keep_at_return_branch` gán thẳng `AVAILABLE`, bỏ qua hàng đợi tại chi nhánh trả | **Đã sửa** — gọi `ReservationService.assign_next_or_release_copy` | `TC_TR03` — **Pass** |
| **COR-3** | `CatalogService.mark_copy_lost` cho phép báo mất bản sách đang `ON_LOAN`/`HELD`/`IN_TRANSIT` | **Đã sửa** — chặn `409` nếu `copy.status != "AVAILABLE"` | `TC_DSH01` — **Pass** |
| **COR-4** | `/desk` và `FineCalculator.pay_fine` chưa giới hạn phạm vi chi nhánh cho `LIBRARIAN` | **Đã sửa** — lọc theo `branch_code` trên `/desk` và chặn `403` khi `LIBRARIAN` thu phạt khác chi nhánh | `TC_FN09`, `TC_AU07` — **Pass** |
| **COR-5** | `ILLService.create_request` chưa kiểm tra `branch_code` tồn tại trước khi insert | **Đã sửa** — trả `BusinessError(..., 404)` khi chi nhánh không tồn tại | `TC_ILL01` — **Pass** |

---

## 4. Ma trận truy vết yêu cầu (`F1–F6`, `CR-1`, `CR-2`)

| Mã yêu cầu | Tên yêu cầu (theo handover / `DESIGN.md`) | Các Test Case bao phủ | Trạng thái |
| :--- | :--- | :--- | :---: |
| **AU** | Đăng nhập tài khoản trường, bảo mật phiên, đổi mật khẩu, chống brute-force & Open Redirect | `TC_AU01`..`TC_AU06`, `TC_AU08` | **Pass** |
| **F1** | Tìm kiếm danh mục dùng chung (tiếng Việt không dấu, ISBN có/không gạch ngang, lọc chi nhánh, `Còn/Tổng`) | `TC_SE01`..`TC_SE05` | **Pass** |
| **F2** | Đặt giữ chỗ & hàng đợi (chặn khi `ON_LOAN`, FIFO, hết hạn 3 ngày, hủy/nhận sách giữ) | `TC_HD01`..`TC_HD03`, `TC_HD05`, `TC_HD06`, `TC_LN05`, `TC_TR02`, `TC_TR04` | **Pass** |
| **F3** | Sách đang mượn & gia hạn (giới hạn 4 SV / 20 GV, SV không gia hạn, GV 1 lần +4 tháng, chặn khi quá hạn / có người chờ) | `TC_LN01`..`TC_LN05` | **Pass** |
| **CO** | Cho mượn tại quầy (phạm vi chi nhánh, idempotency, dời ngày nghỉ, trạng thái hợp lệ) | `TC_CO01`, `TC_CO02`, `TC_LN01`, `TC_LN02`, `TC_HD06`, `TC_AU07` | **Pass** |
| **F4** | Trả sách, trả khác chi nhánh (`IN_TRANSIT` / giữ cho người chờ) & nhập bù biên bản mất mạng | `TC_RT01`, `TC_RT02`, `TC_TR01`..`TC_TR04` | **Pass** |
| **F5** | Tính phạt & vi phạm theo ngày mở cửa (đúng hạn 0đ, SV 2.000đ trần 200.000đ + `-5` `REN_LUYEN`, GV 0đ + `-5` `THI_DUA`, bỏ qua lễ & Chủ nhật) | `TC_FN01`..`TC_FN09`, `TC_CO01`, `TC_RT01`, `TC_RT02` | **Pass** |
| **F6** | Dashboard 5 trạng thái, kiểm kê, báo mất, thêm sách, phân quyền chi nhánh `TT03`/`CN10`, bản đồ 3 chi nhánh + ĐH ABC | `TC_DSH01`, `TC_AU07`, `TC_AU08`, `TC_SE05` | **Pass** |
| **AUD** | Ghi nhận bất biến `AuditLog` | `TC_DSH01` | **Pass** |
| **CR-1** | Mượn liên thư viện (`ĐH ABC`), vòng đời đầy đủ, lý do từ chối bắt buộc, chặn khi `PAUSED` | `TC_ILL01` | **Pass** |
| **CR-2** | Công tắc ưu tiên Giảng viên (`lecturer_priority_enabled`, không đẩy người đã `READY_FOR_PICKUP`) | `TC_HD04` | **Pass** |

---

## 5. Ghi chú về `COR-1..COR-5` và `StrEnum`

1. **`COR-1..COR-5`:** Tất cả 5 lỗi nghiệp vụ từng nêu trong [EVOLUTION_AND_MAINTENANCE_EVALUATION.md](file:///c:/Users/BAIMONE/Desktop/LBR/LibrarySystem/docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md) đều đã được vá trong `app/services/` và **đã vượt qua kiểm thử hồi quy** trong bộ `tests/` mới (`TC_RT02`, `TC_TR03`, `TC_DSH01`, `TC_FN09`, `TC_AU07`, `TC_ILL01`).
2. **`StrEnum` (liên quan task `T0.3` trong `docs/AI_DEV_TASKS.md`):**
   - Trong mã nguồn **`app/` (v1.0)** đang kiểm thử: **chưa sử dụng `StrEnum`** (`0` kết quả tìm kiếm), các trạng thái/vai trò (`"AVAILABLE"`, `"ON_LOAN"`, `"HELD"`, `"IN_TRANSIT"`, `"LOST"`, `"LIBRARIAN"`, `"REN_LUYEN"`, `"THI_DUA"`, ...) vẫn là chuỗi literal. Điều này tiềm ẩn rủi ro gõ sai chuỗi khi bảo trì dài hạn.
   - Trong nhánh kiến trúc đích **`backend/src/domain/enums.py` (v2.0)**: đã chuyển sang `StrEnum` (`Role`, `CopyStatus`, `LoanStatus`, `HoldStatus`, `EbookLoanStatus`, `EbookHoldStatus`, `TransferReason`, `TransferStatus`, ...).
   - Khi tiếp tục bảo trì `app/` (nếu còn dùng song song v1.0), khuyến nghị hoàn tất task `T0.3` hoặc thống nhất dùng bản v2.0.
3. **Khóa brute-force trong RAM:** `AuthService._failed_attempts` lưu trong bộ nhớ tiến trình; khi chạy nhiều worker cần chuyển sang Redis/CSDL (đã có trong thiết kế v2.0).

---

## 6. Open questions (các điểm yêu cầu còn mơ hồ cần PM chốt)

Tổng hợp từ `docs/Bốn cuốn sách(2).docx` (§17 / Request #3) và đối chiếu hành vi hiện tại của `app/` (không tự đoán hoặc thêm requirement mới):

1. **Hàng đợi giữ chỗ khi toàn bộ bản đều `ON_LOAN`:** Quy tắc chặn đặt giữ khi sách đang `ON_LOAN` xung đột với kịch bản "chặn GV gia hạn khi có người đang chờ". Hiện `app/` cho phép sinh `PENDING_TRANSFER` khi còn bản ở chi nhánh khác (dùng trong `TC_LN05`), nhưng chặn đặt giữ khi cả 3 chi nhánh đều hết bản `AVAILABLE`.
2. **Định nghĩa "1 tháng" / "4 tháng":** Cộng theo 30 ngày hay theo tháng lịch (`31/01 -> 28/02`)? Hiện `app/` dùng tháng lịch (`app/utils.py::add_months`).
3. **Quy tắc trừ `5` điểm rèn luyện / điểm thi đua:** Trừ mỗi khoản mượn trả trễ, mỗi cuốn sách hay mỗi ngày trễ? Hiện `app/` trừ `5` điểm trên mỗi bản ghi `Fine` (mỗi khoản mượn trả trễ).
4. **Trần phạt `200.000đ`:** Áp dụng theo từng cuốn hay trên tổng giao dịch? Hiện `app/` áp trần theo từng khoản mượn / từng cuốn.
5. **Chặn mượn mới khi đang có nợ phạt / sách quá hạn:** Có chặn checkout không? Hiện `app/` không chặn checkout khi bạn đọc còn `Fine` chưa thanh toán.
6. **Thời hạn giữ chỗ `3 ngày`:** Tính theo 3 ngày lịch (72 giờ) hay 3 ngày mở cửa? Hiện `app/` tính theo `timedelta(days=3)` (ngày lịch).
7. **Lịch ngày nghỉ khi trả khác chi nhánh:** Dùng lịch của chi nhánh sở hữu (A) hay chi nhánh trả (B)? Hiện `app/` sau khi vá `COR-1` dùng lịch của chi nhánh trả (B).
8. **Số ngày tối đa cho phép nhập bù biên bản mất mạng:** Có giới hạn số ngày lùi về quá khứ không? Hiện `app/` chỉ kiểm tra `borrow_date <= return_date <= today` và bắt buộc `return_note`.
9. **Xác nhận "tiếp tục dạy môn" khi GV gia hạn:** Có cần bước duyệt thủ công của khoa/thủ thư không? Hiện `app/` cho phép GV tự gia hạn 1 lần trực tiếp nếu đủ điều kiện.
10. **Thẩm quyền đánh dấu `LOST`:** Chỉ `ADMIN`/`INVENTORY` hay cả `LIBRARIAN` chi nhánh? Hiện `app/` cho phép cả `LIBRARIAN` (trong chi nhánh mình), `INVENTORY` và `ADMIN` khi bản sách ở trạng thái `AVAILABLE`.
11. **Đăng nhập SSO so với local login:** Khi triển khai thật dùng SSO trường (OAuth2/OIDC) hay tài khoản local? (Trong v1.0 là local cookie auth; v2.0 hỗ trợ dual-mode `AUTH_MODE=oidc|local`.)
12. **Quy mô kiểm thử hiệu năng (`50k` đầu sách / `200k` bản) & kênh thông báo:** Cần chốt ngưỡng đo cụ thể và kênh nhắc hạn (Email/SMS/In-app) cho giai đoạn tiếp theo.

---

## 7. Output tóm tắt thực tế từ `pytest tests -v`

```text
OS: Windows-10-10.0.26300-SP0
Python: 3.11.10
pytest: 8.3.5
SQLite: 3.46.1
============================= test session starts =============================
platform win32 -- Python 3.11.10, pytest-8.3.5, pluggy-1.7.0 -- C:\Users\BAIMONE\Desktop\LBR\LibrarySystem\.venv\bin\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\BAIMONE\Desktop\LBR\LibrarySystem
plugins: anyio-4.16.0
collecting ... collected 46 items

tests/test_auth.py::test_tc_au01_valid_login_cookie_and_security_headers PASSED [  2%]
tests/test_auth.py::test_tc_au02_invalid_password_and_unknown_user_generic_error PASSED [  4%]
tests/test_auth.py::test_tc_au03_logout_post_only_and_protected_routes_require_auth PASSED [  6%]
tests/test_auth.py::test_tc_au04_bruteforce_lockout_after_five_failures PASSED [  8%]
tests/test_auth.py::test_tc_au05_change_password_and_validation PASSED   [ 10%]
tests/test_auth.py::test_tc_au06_safe_next_url_blocks_open_redirect PASSED [ 13%]
tests/test_auth.py::test_tc_au07_tt03_cannot_checkout_or_mutate_cn10_data PASSED [ 15%]
tests/test_auth.py::test_tc_au08_student_blocked_from_staff_and_admin_routes PASSED [ 17%]
tests/test_borrow_return.py::test_tc_ln01_student_limit_four_and_calendar_month_due PASSED [ 19%]
tests/test_borrow_return.py::test_tc_ln02_lecturer_limit_twenty_and_four_month_due PASSED [ 21%]
tests/test_borrow_return.py::test_tc_co01_due_date_shifted_when_falling_on_closed_sunday_or_holiday PASSED [ 23%]
tests/test_borrow_return.py::test_tc_co02_checkout_rejects_unavailable_invalid_and_replays_idempotency PASSED [ 26%]
tests/test_borrow_return.py::test_tc_ln03_student_cannot_renew_and_button_hidden_in_ui PASSED [ 28%]
tests/test_borrow_return.py::test_tc_ln04_lecturer_renew_once_blocks_second_and_overdue PASSED [ 30%]
tests/test_borrow_return.py::test_tc_ln05_lecturer_renew_blocked_when_waiting_reservation_exists PASSED [ 32%]
tests/test_borrow_return.py::test_tc_rt01_offline_backdated_return_validation_and_fine PASSED [ 34%]
tests/test_borrow_return.py::test_tc_rt02_cross_branch_return_uses_return_branch_closed_weekday_cor1 PASSED [ 36%]
tests/test_catalog_search.py::test_tc_se01_accentless_vietnamese_title_search PASSED [ 39%]
tests/test_catalog_search.py::test_tc_se02_case_insensitive_author_and_partial_keyword PASSED [ 41%]
tests/test_catalog_search.py::test_tc_se03_isbn_with_and_without_dashes PASSED [ 43%]
tests/test_catalog_search.py::test_tc_se04_branch_filter_and_available_total_counts PASSED [ 45%]
tests/test_catalog_search.py::test_tc_se05_book_detail_and_branches_map_page PASSED [ 47%]
tests/test_fine_calculator.py::test_tc_fn01_student_on_time_and_early_return_zero_fine PASSED [ 50%]
tests/test_fine_calculator.py::test_tc_fn02_student_one_open_day_late PASSED [ 52%]
tests/test_fine_calculator.py::test_tc_fn03_student_fine_cap_at_200k[99-198000] PASSED [ 54%]
tests/test_fine_calculator.py::test_tc_fn03_student_fine_cap_at_200k[100-200000] PASSED [ 56%]
tests/test_fine_calculator.py::test_tc_fn03_student_fine_cap_at_200k[101-200000] PASSED [ 58%]
tests/test_fine_calculator.py::test_tc_fn03_student_fine_cap_at_200k[365-200000] PASSED [ 60%]
tests/test_fine_calculator.py::test_tc_fn04_lecturer_ten_days_late_zero_vnd_merit_points PASSED [ 63%]
tests/test_fine_calculator.py::test_tc_fn05_due_wednesday_thu_fri_holidays_return_saturday_one_late_day PASSED [ 65%]
tests/test_fine_calculator.py::test_tc_fn06_all_days_after_due_closed_returns_zero_fine PASSED [ 67%]
tests/test_fine_calculator.py::test_tc_fn07_sunday_skipped_via_callable_predicate PASSED [ 69%]
tests/test_fine_calculator.py::test_tc_fn08_policy_config_used_without_hardcode PASSED [ 71%]
tests/test_fine_calculator.py::test_tc_fn09_pay_fine_lifecycle_and_branch_scope PASSED [ 73%]
tests/test_reservations.py::test_tc_hd01_reserve_local_and_cross_branch_pending_transfer PASSED [ 76%]
tests/test_reservations.py::test_tc_hd02_reserve_blocked_when_all_copies_on_loan_even_overdue PASSED [ 78%]
tests/test_reservations.py::test_tc_hd03_duplicate_hold_and_already_borrowing_blocked PASSED [ 80%]
tests/test_reservations.py::test_tc_hd04_fifo_queue_and_lecturer_priority_toggle_cr2 PASSED [ 82%]
tests/test_reservations.py::test_tc_hd05_hold_expires_after_three_days_and_promotes_next PASSED [ 84%]
tests/test_reservations.py::test_tc_hd06_cancel_and_checkout_held_copy_rules PASSED [ 86%]
tests/test_transfers_ill.py::test_tc_tr01_cross_branch_return_in_transit_and_confirm_received PASSED [ 89%]
tests/test_transfers_ill.py::test_tc_tr02_cross_branch_return_kept_immediately_for_local_waiter PASSED [ 91%]
tests/test_transfers_ill.py::test_tc_tr03_keep_at_return_branch_checks_waiter_queue_cor2 PASSED [ 93%]
tests/test_transfers_ill.py::test_tc_tr04_reservation_transfer_create_and_receive PASSED [ 95%]
tests/test_transfers_ill.py::test_tc_ill01_full_lifecycle_reject_pause_and_branch_validation_cor5 PASSED [ 97%]
tests/test_transfers_ill.py::test_tc_dsh01_mark_lost_cor3_dashboard_five_states_and_audit_log PASSED [100%]

============================== warnings summary ===============================
.venv\lib\python3.11\site-packages\starlette\testclient.py:37
  C:\Users\BAIMONE\Desktop\LBR\LibrarySystem\.venv\bin\python.exe ...
  DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 46 passed, 1 warning in 32.66s ========================
```
