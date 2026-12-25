# Báo cáo Kiểm thử Hệ thống (TEST_REPORT) — `LibrarySystem`

> **Vai trò thực hiện:** Tester (môn CNPM thực hành)  
> **Nguồn yêu cầu chính thức:** `docs/Bốn cuốn sách(2).docx`, `docs/AI_DEV_TASKS.md`, `README.md`, `docs/HANDOVER.md`, `docs/DESIGN.md`, `docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md`  
> **Phạm vi dữ liệu kiểm thử:** 3 chi nhánh (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè), thư viện đối tác giả lập `ĐH ABC`, 14 tài khoản chuẩn (`seed.py`).  
> **Ràng buộc:** Không sửa mã nguồn `app/`; không tự tạo requirement mới ngoài `docs/`.

---

## 1. Thông tin lần chạy & Môi trường

| Mục | Chi tiết |
| :--- | :--- |
| **Ngày giờ chạy** | `2026-12-25 22:20:25 – 22:21:10 +07:00` (UTC+7) |
| **Hệ điều hành** | Windows (`win32`) |
| **Python** | `3.14.4` (`C:\Users\Admin\AppData\Local\Python\bin\python.exe`) |
| **Framework kiểm thử** | `pytest 8.4.2`, `pluggy 1.7.0`, `anyio 4.13.0` |
| **Thư viện chính** | `fastapi 0.136.0`, `SQLAlchemy 2.1.10`, `httpx 0.28.1`, `Jinja2 3.1.6`, `uvicorn 0.46.0` |
| **CSDL kiểm thử** | SQLite file tạm cô lập tại thư mục tạm hệ điều hành (`library_system_tests_<pid>.db`), không chạm `library.db` thật |
| **Giả lập thời gian** | `app.clock.set_mock_now()` (UTC+7), tự động `reset_clock()` sau mỗi test |
| **Commit tham chiếu** | `bb353c0` (`main`) |
| **Tổng kết `pytest tests -v`** | **65 / 65 PASSED** (`40.69s`, `0` failed, `0` skipped) |
| **Kiểm chứng chéo `pytest tester -v`** | **27 / 27 PASSED** (`21.50s`, `0` failed, `0` skipped) |

> **Lưu ý về chạy `pytest -v` ở thư mục gốc:** Repo hiện có cả `tests/` (bộ kiểm thử chính thức mới tạo theo handover), `tester/` (bộ cũ đã đồng bộ ở commit `0b68b84`) và `backend/tests/` (bộ kiểm thử kiến trúc v2.0 Hexagonal). Báo cáo này chạy đầy đủ `pytest tests -v` (65 test) và đối chiếu `pytest tester -v` (27 test).

---

## 2. Bảng chi tiết Test Case

### 2.1 `tests/test_auth.py` — Xác thực, Phiên & Phân quyền API

| TC_ID | Tên hàm test | Requirement | Loại | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| `TC-AU-01` | `test_student_login_and_no_renew_button` | AU (AU-01), F3 (LN-03) | Integration / UI | PASS |
| `TC-AU-02` | `test_lecturer_and_librarian_login_redirect` | AU (AU-02, AU-05) | Integration | PASS |
| `TC-AU-03` | `test_invalid_login_generic_error_and_no_self_register` | AU (AU-03) | Security / Integration | PASS |
| `TC-AU-04` | `test_bruteforce_lockout_after_5_failed_attempts` | AU | Security | PASS |
| `TC-AU-05` | `test_unauthenticated_access_blocked_and_html_redirects` | AU, F1 | Security / Integration | PASS |
| `TC-AU-06` | `test_logout_requires_post_and_clears_session` | AU (AU-06) | Security / Integration | PASS |
| `TC-AU-07` | `test_open_redirect_prevented_on_login` | AU | Security | PASS |
| `TC-AU-08` | `test_change_password_flow_and_validation` | AU | Integration | PASS |
| `TC-AU-09` | `test_security_headers_and_health_endpoint` | AU, ARC-01 | Security / System | PASS |
| `TC-AU-10` | `test_tt03_cannot_checkout_or_mutate_cn10_at_api_and_service` | CO, F4, F5, F6 (ARC-08, SC-05, COR-4) | Security / API | PASS |
| `TC-AU-11` | `test_role_boundaries_student_and_accountant` | AU, F6 (SC-03, SC-06) | Security / API | PASS |

### 2.2 `tests/test_fine_calculator.py` — Tính phạt, Vi phạm & Báo cáo Kế toán

| TC_ID | Tên hàm test | Requirement | Loại | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| `TC-FN-01` | `test_student_returned_before_or_on_due_date_is_zero` | F5 (RT-01, RT-02, DT3-R1) | Unit | PASS |
| `TC-FN-02` | `test_student_late_1_open_day` | F5 (RT-03, DT3-R3a) | Unit (Biên) | PASS |
| `TC-FN-03` | `test_student_late_5_and_99_open_days` | F5 (RT-04, DT3-R3b, DT3-R3c) | Unit (Biên) | PASS |
| `TC-FN-04a` | `test_student_fine_capped_at_200000[100]` | F5 (RT-05, DT3-R4a) | Unit (Biên) | PASS |
| `TC-FN-04b` | `test_student_fine_capped_at_200000[101]` | F5 (RT-06, DT3-R4b) | Unit (Biên) | PASS |
| `TC-FN-04c` | `test_student_fine_capped_at_200000[365]` | F5 (RT-06, DT3-R4b) | Unit (Biên) | PASS |
| `TC-FN-05` | `test_lecturer_late_10_days_zero_vnd_deducts_thi_dua` | F5 (RT-07, DT3-R6) | Unit | PASS |
| `TC-FN-06` | `test_lecturer_on_time_zero_and_no_violation` | F5 (DT3-R5) | Unit | PASS |
| `TC-FN-07` | `test_skip_thu_fri_holidays_wed_due_sat_return_is_1_late_day` | F5 (RT-13) | Unit (Biên ngày lễ) | PASS |
| `TC-FN-08` | `test_all_days_after_due_are_closed_means_no_fine` | F5 (DT3-R2, RT-12) | Unit | PASS |
| `TC-FN-09` | `test_callable_closed_days_skips_sunday_and_holidays` | F5 (ARC-03) | Unit | PASS |
| `TC-FN-10` | `test_dynamic_policy_changes_fine_calculation` | F5 (ARC-02) | Integration | PASS |
| `TC-FN-11` | `test_return_book_uses_return_branch_closed_weekday_cor1` | F4, F5 (COR-1) | Integration / Regression | PASS |
| `TC-FN-12` | `test_pay_fine_branch_scoping_and_audit_cor4` | F5 (FN-02, COR-4) | Integration / Security | PASS |
| `TC-FN-13` | `test_accountant_export_fines_csv` | F5, F6 (FN-04, FN-07) | Integration / API | PASS |

### 2.3 `tests/test_catalog_search.py` — Tìm kiếm danh mục, Dashboard, Kiểm kê & Bản đồ

| TC_ID | Tên hàm test | Requirement | Loại | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| `TC-SE-01` | `test_search_vietnamese_accentless_matches_accented` | F1 (SE-01, SE-05) | Integration | PASS |
| `TC-SE-02` | `test_search_partial_keyword_and_author` | F1 (SE-02, SE-04) | Integration | PASS |
| `TC-SE-03` | `test_search_isbn_with_and_without_hyphens` | F1 (SE-03) | Integration | PASS |
| `TC-SE-04` | `test_search_available_count_across_5_copy_statuses` | F1 (SE-07, SE-13) | Integration | PASS |
| `TC-SE-05` | `test_search_branch_filter_and_sql_injection_safe` | F1 (SC-01) | Security / Integration | PASS |
| `TC-SE-06` | `test_search_performance_under_1_second` | F1 (PF-01) | Performance (dữ liệu seed) | PASS |
| `TC-SE-07` | `test_books_page_renders_search_results` | F1 (SE-05, UI-02) | Integration / UI | PASS |
| `TC-SE-08` | `test_dashboard_inventory_sum_and_branch_scoping` | F6 (DSH-01..DSH-03) | Integration / Security | PASS |
| `TC-SE-09` | `test_add_book_and_copy_and_mark_lost_cor3` | F6 (R6 addBook, COR-3) | Integration / Regression | PASS |
| `TC-SE-10` | `test_branches_page_shows_3_branches_map_and_partner` | F6 (BR-01..BR-03) | Integration / UI | PASS |

### 2.4 `tests/test_borrow_return.py` — Mượn tại quầy, Gia hạn, Trả khác chi nhánh & Offline

| TC_ID | Tên hàm test | Requirement | Loại | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| `TC-CO-01` | `test_checkout_student_and_lecturer_due_dates` | CO (CO-01, CO-02), F3 | Integration | PASS |
| `TC-CO-02` | `test_checkout_due_date_shifts_when_landing_on_sunday_or_holiday` | CO (CO-10), F5 | Integration / Biên lịch | PASS |
| `TC-F3-01` | `test_student_max_4_books_limit` | F3, CO (CO-03, DT1-R5, DT1-R6) | Integration (Biên 4/5) | PASS |
| `TC-F3-02` | `test_lecturer_max_20_books_limit` | F3, CO (CO-04) | Integration (Biên 20/21) | PASS |
| `TC-CO-03` | `test_checkout_invalid_codes_non_available_and_held_checks` | CO (CO-05..CO-09) | Integration | PASS |
| `TC-CO-04` | `test_checkout_idempotency_prevents_double_loan` | CO (CO-14, ARC-07) | Integration | PASS |
| `TC-F3-03` | `test_student_cannot_renew_loan` | F3 (LN-03, DT2-R1, SC-03) | Security / Integration | PASS |
| `TC-F3-04` | `test_lecturer_renew_once_plus_4_months_and_block_second_or_overdue` | F3 (LN-04, LN-05, DT2-R4, DT2-R6) | Integration | PASS |
| `TC-F3-05` | `test_lecturer_renew_blocked_when_reservation_waiting` | F3 (Tiêu chí chặn gia hạn) | Integration | PASS |
| `TC-F4-01` | `test_return_same_branch_invalid_barcode_and_double_return` | F4 (RT-01, RT-08, RT-09, RT-11) | Integration | PASS |
| `TC-F4-02` | `test_cross_branch_return_in_transit_and_no_extra_fee` | F4 (TR-01, TR-05, DT6-R3, DT6-R4) | Integration | PASS |
| `TC-F4-03` | `test_cross_branch_return_kept_for_waiting_reservation_at_return_branch` | F4 (TR-04, DT6-R5, ST-C08) | Integration | PASS |
| `TC-F4-04` | `test_offline_return_requires_valid_date_and_note` | F4 (RT-14, RT-15, IT-13) | Integration | PASS |
| `TC-F4-05` | `test_desk_return_endpoint_handles_bad_date_format` | F4 (RT-15) | Integration / API | PASS |

### 2.5 `tests/test_reservations.py` — Giữ chỗ, FIFO, Hết hạn 3 ngày & Ưu tiên GV (CR-2)

| TC_ID | Tên hàm test | Requirement | Loại | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| `TC-HD-01` | `test_reserve_local_available_sets_ready_and_3_day_expiry` | F2 (HD-01, DT4-R5, ST-H01) | Integration | PASS |
| `TC-HD-02` | `test_reserve_remote_available_creates_pending_transfer` | F2 (HD-06, DT4-R7, ST-H02) | Integration | PASS |
| `TC-HD-03` | `test_reserve_blocked_when_all_copies_on_loan_even_overdue` | F2 (HD-02, DT4-R2, ST-X02) | Integration | PASS |
| `TC-HD-04` | `test_duplicate_reservation_blocked` | F2 (HD-03, DT4-R3) | Integration | PASS |
| `TC-HD-05` | `test_fifo_queue_when_lecturer_priority_disabled` | F2 (HD-04, HD-05, DT4-R6), CR-2 | Integration | PASS |
| `TC-HD-06` | `test_lecturer_priority_enabled_keeps_ready_and_fifo_within_role` | CR-2, F2 | Integration | PASS |
| `TC-HD-07` | `test_hold_expiry_after_3_days_releases_or_promotes_next` | F2 (HD-09, ST-C04, ST-C05, ST-H04, ARC-04) | Integration (`set_mock_now`) | PASS |
| `TC-HD-08` | `test_cancel_reservation_and_owner_check` | F2 (ST-C05) | Integration / Security | PASS |
| `TC-CR2-01` | `test_admin_toggle_lecturer_priority_switch_and_audit` | CR-2 | Integration / API | PASS |

### 2.6 `tests/test_transfers_ill.py` — Điều chuyển chi nhánh & Liên thư viện ĐH ABC (CR-1)

| TC_ID | Tên hàm test | Requirement | Loại | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| `TC-TR-01` | `test_reservation_transfer_create_and_receive_flow` | F2, F4 (HD-07, HD-08, ST-C11, ST-C12) | Integration / Security | PASS |
| `TC-TR-02` | `test_cross_branch_return_confirm_received_back_at_owner` | F4 (TR-02, ST-S01) | Integration | PASS |
| `TC-TR-03` | `test_keep_at_return_branch_with_and_without_waiting_hold_cor2` | F4 (TR-03, ST-S02, COR-2) | Integration / Regression | PASS |
| `TC-ILL-01` | `test_ill_full_lifecycle_and_audit_log` | CR-1 (IT-09) | Integration (State Machine) | PASS |
| `TC-ILL-02` | `test_ill_reject_requires_reason_and_invalid_jump_blocked` | CR-1 | Integration (State Machine) | PASS |
| `TC-ILL-03` | `test_ill_paused_partner_and_branch_role_permissions_cor5` | CR-1 (COR-5) | Integration / Security | PASS |

---

## 3. Lỗi phát hiện / đã sửa

### 3.1 Lỗi mới phát hiện trong đợt chạy này
- **Không phát hiện lỗi nghiệp vụ chặn chức năng nào** trong bộ 65 test case của `tests/` và 27 test case hồi quy của `tester/`.
- **Không cần sửa bất kỳ dòng mã nào trong `app/`.**

### 3.2 Trạng thái các lỗi đã biết (`COR-1..COR-5` & `tester/`) từ commit `0b68b84`
Toàn bộ 5 lỗi nghiệp vụ ghi nhận trong `docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md` **đã được sửa sẵn trong `app/` trước đợt kiểm thử này** và đã được xác minh lại bằng hồi quy trong cả `tests/` và `tester/`:

| Mã | Vị trí trong `app/` | Nội dung đã khắc phục | Test xác minh | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **COR-1** | `app/services/borrow_service.py` (`return_book`) | Lấy `closed_weekday` theo chi nhánh trả (`librarian.branch_code`) thay vì chi nhánh sở hữu bản sách. | `TC-FN-11`, `tester/test_cor_fixes.py::test_cor1_*` | ĐÃ SỬA & PASS |
| **COR-2** | `app/services/transfer_service.py` (`keep_at_return_branch`) | Gọi `ReservationService.assign_next_or_release_copy(...)` trước khi đặt `AVAILABLE`. | `TC-TR-03`, `tester/test_cor_fixes.py::test_cor2_*` | ĐÃ SỬA & PASS |
| **COR-3** | `app/services/catalog_service.py` (`mark_copy_lost`) | Chỉ cho phép báo thất lạc từ trạng thái `AVAILABLE` (các trạng thái khác trả `409`). | `TC-SE-09`, `tester/test_cor_fixes.py::test_cor3_*` | ĐÃ SỬA & PASS |
| **COR-4** | `app/routers/circulation.py` & `app/services/fine_calculator.py` | Lọc danh sách chưa thu theo chi nhánh trên `/desk` và chặn `LIBRARIAN` thu phạt chi nhánh khác (`403`). | `TC-AU-10`, `TC-FN-12`, `tester/test_cor_fixes.py::test_cor4_*` | ĐÃ SỬA & PASS |
| **COR-5** | `app/services/ill_service.py` (`create_request`) | Kiểm tra `Branch` tồn tại trước khi tạo `ILLRequest`, trả `BusinessError(404)` thay vì `IntegrityError`. | `TC-ILL-03`, `tester/test_cor_fixes.py::test_cor5_*` | ĐÃ SỬA & PASS |
| **T0.1** | `tester/test_*.py` | Đã đồng bộ `unquote_plus`, `POST /logout`, đăng nhập trước `/books` (`27/27 PASSED`). | `pytest tester -v` | ĐÃ SỬA & PASS |

### 3.3 Ghi chú nợ kỹ thuật `StrEnum` (`T0.3` trong `docs/AI_DEV_TASKS.md`)
- Qua rà soát tĩnh thư mục `app/**/*.py`, hiện vẫn còn **111 vị trí** dùng magic string cho trạng thái/vai trò/loại điểm (`"AVAILABLE"`, `"ON_LOAN"`, `"HELD"`, `"IN_TRANSIT"`, `"LOST"`, `"READY_FOR_PICKUP"`, `"PENDING_TRANSFER"`, `"LIBRARIAN"`, `"REN_LUYEN"`, `"THI_DUA"`) và **0 lớp `StrEnum`**.
- Mục `T0.3` (chuẩn hóa bằng `StrEnum` và tách `.env.example`) **chưa hoàn thành** và thuộc hạng mục Preventive Maintenance tiếp theo (không sửa trong đợt test này để tuân thủ ràng buộc không đụng `app/`).

---

## 4. Đối chiếu ma trận truy vết (`F1–F6`, `CR-1`, `CR-2`)

| Mã yêu cầu | Mô tả theo `docs/Bốn cuốn sách(2).docx` | Module `app/` chịu trách nhiệm | File test & TC_ID bao phủ | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| **AU** | Đăng nhập mã SV/GV/Nhân sự trường, không tự đăng ký, đăng xuất an toàn, đổi mật khẩu | `auth_service.py`, `routers/auth.py`, `deps.py` | `test_auth.py` (`TC-AU-01`..`TC-AU-09`, `TC-AU-11`) | PASS (11/11) |
| **CO** | Mượn tại quầy, hạn mức SV/GV, chặn mã sai/không khả dụng, chống bấm đúp, phân quyền chi nhánh | `borrow_service.py`, `routers/circulation.py` | `test_borrow_return.py` (`TC-CO-01`..`TC-CO-04`), `test_auth.py` (`TC-AU-10`) | PASS |
| **F1** | Tìm sách tên / tác giả / ISBN không dấu, không gạch ngang, `< 1s`, số bản còn/tổng | `catalog_service.py`, `routers/catalog.py`, `utils.py` | `test_catalog_search.py` (`TC-SE-01`..`TC-SE-07`) | PASS (7/7) |
| **F2** | Xem tình trạng, đặt giữ chỗ khi `AVAILABLE` (chặn `ON_LOAN`), FIFO, hết hạn 3 ngày | `reservation_service.py`, `transfer_service.py`, `clock.py` | `test_reservations.py` (`TC-HD-01`..`TC-HD-08`), `test_transfers_ill.py` (`TC-TR-01`) | PASS |
| **F3** | Sách đang mượn & gia hạn: SV 4 cuốn / không gia hạn; GV 20 cuốn / 1 lần +4 tháng / chặn khi có người chờ | `borrow_service.py`, `routers/reader.py` | `test_borrow_return.py` (`TC-F3-01`..`TC-F3-05`), `test_auth.py` (`TC-AU-01`) | PASS |
| **F4** | Trả sách, trả khác chi nhánh (`IN_TRANSIT` về A hoặc giữ lại B), điều chuyển, nhập bù offline | `borrow_service.py`, `transfer_service.py` | `test_borrow_return.py` (`TC-F4-01`..`TC-F4-05`), `test_transfers_ill.py` (`TC-TR-01`..`TC-TR-03`) | PASS |
| **F5** | Tính phạt theo ngày mở cửa: SV `2.000đ`/ngày trần `200.000đ` + 5 `REN_LUYEN`; GV `0đ` + 5 `THI_DUA`; thu phạt & CSV | `fine_calculator.py`, `calendar_service.py`, `policy_service.py` | `test_fine_calculator.py` (`TC-FN-01`..`TC-FN-13`) | PASS (15/15) |
| **F6** | Dashboard 5 trạng thái, kiểm kê, thêm sách (`R6 addBook`), báo mất, bản đồ 3 chi nhánh + ĐH ABC + chỉ đường | `dashboard_service.py`, `catalog_service.py`, `routers/admin.py`, `routers/catalog.py` | `test_catalog_search.py` (`TC-SE-08`..`TC-SE-10`), `test_fine_calculator.py` (`TC-FN-13`) | PASS |
| **CR-1** | Mượn liên thư viện (ĐH ABC): vòng đời ILL, bắt buộc lý do từ chối, chặn khi đối tác `PAUSED` | `ill_service.py`, `routers/reader.py`, `routers/circulation.py` | `test_transfers_ill.py` (`TC-ILL-01`..`TC-ILL-03`) | PASS (3/3) |
| **CR-2** | Công tắc ưu tiên Giảng viên (`lecturer_priority_enabled`), giữ FIFO cùng nhóm & không đẩy người đã `READY_FOR_PICKUP` | `reservation_service.py`, `policy_service.py` | `test_reservations.py` (`TC-HD-05`, `TC-HD-06`, `TC-CR2-01`) | PASS (3/3) |

---

## 5. Open questions (Các yêu cầu còn mơ hồ từ `docs/Bốn cuốn sách(2).docx`)

Các điểm sau chưa có phản hồi cuối cùng từ Customer trong Request #3 / mục 17 của `docs/Bốn cuốn sách(2).docx` (hiện test kiểm chứng theo hành vi đang cài đặt trong `app/`):

1. **Mâu thuẫn giữ chỗ vs chặn gia hạn:** Request #2 quy định sách `ON_LOAN` (kể cả quá hạn) không được đặt giữ chỗ, nhưng tiêu chí F3 vẫn yêu cầu "chặn gia hạn khi có người giữ chỗ". Thực tế hiện chỉ xảy ra khi đầu sách có nhiều bản (bản khác đang `AVAILABLE` ở chi nhánh khác tạo `PENDING_TRANSFER`).
2. **Định nghĩa hàng đợi FIFO & phạm vi chi nhánh:** Hàng đợi tính chung theo đầu sách nhưng `assign_next_or_release_copy` khi trả sách lại ưu tiên người chờ có `pickup_branch_code == copy.branch_code`. Cần Customer chốt rõ FIFO toàn hệ thống hay ưu tiên tại chi nhánh có sách.
3. **Cách tính thời hạn "1 tháng" & "1 học kỳ":** `app/utils.py::add_months` đang cộng tháng lịch (`31/01 + 1 tháng = 28/02` hoặc `29/02`) và `4` tháng cố định cho GV; cần xác nhận chính thức thay vì `30` ngày cố định.
4. **Phạm vi mức trần `200.000đ` và điểm trừ `5` điểm:** Hiện hệ thống tính trần `200.000đ` và trừ `5` điểm **cho từng cuốn trả trễ**; chưa rõ Customer muốn tính theo từng cuốn hay gộp theo tổng lần trả.
5. **Chặn mượn sau khi bỏ quy tắc nợ phạt > `50.000đ`:** Chưa có quy tắc thay thế (nợ phạt hoặc đang có sách quá hạn có được mượn tiếp không). Hiện `BorrowService.checkout` không chặn khi có nợ phạt hoặc sách quá hạn.
6. **Xác nhận "tiếp tục dạy môn" khi GV gia hạn:** Hiện GV tự bấm gia hạn mà không cần thủ thư duyệt hay checkbox xác nhận môn học.
7. **Lịch nghỉ áp dụng khi trả khác chi nhánh:** Code hiện tại (`COR-1`) dùng lịch đóng cửa/lễ của **chi nhánh trả**; cần Customer xác nhận giữa lịch chi nhánh trả hay chi nhánh sở hữu.
8. **Số ngày tối đa được lùi khi nhập bù biên bản mất mạng:** Hiện chỉ kiểm tra `borrow_date <= return_date <= today` và bắt buộc `return_note`, chưa giới hạn số ngày lùi tối đa (đề xuất trong doc là `7` ngày).
9. **Thời hạn giữ chỗ 3 ngày:** Hiện tính theo `timedelta(days=3)` (ngày lịch), chưa trừ ngày đóng cửa/ngày lễ.
10. **Ngưỡng dữ liệu mẫu lớn để benchmark `< 1 giây`:** `TC-SE-06` hiện đo trên bộ `seed.py` mặc định (`8` đầu sách / `48` bản); chưa có `seed_large.py` (`50.000` đầu sách / `200.000` bản theo đề xuất trong doc) để benchmark tải cao.
11. **Phân biệt phạm vi E-book (Lab 2):** `docs/Bốn cuốn sách(2).docx` có phần Lab 2 mô tả mượn/đọc e-book (license, hàng đợi 24h, đồng bộ ĐH ABC), nhưng code `app/` v1.0 hiện chưa triển khai phân hệ e-book (đang ở lộ trình Giai đoạn 5 trong `docs/AI_DEV_TASKS.md`).
12. **Tài khoản `INVENTORY` / `KHO01` và chuyển trạng thái `LOST`:** Cần Customer xác nhận chính thức ai được phép báo thất lạc và có cho phép báo mất khi bản sách đang `ON_LOAN` (hiện `COR-3` chỉ cho từ `AVAILABLE`).

---

## 6. Output tóm tắt `pytest tests -v`

```text
============================= test session starts =============================
platform win32 -- Python 3.14.4, pytest-8.4.2, pluggy-1.7.0 -- C:\Users\Admin\AppData\Local\Python\pythoncore-3.14-64\python.exe
cachedir: .pytest_cache
rootdir: G:\LibrarySystem
plugins: anyio-4.13.0
collecting ... collected 65 items

tests/test_auth.py::test_student_login_and_no_renew_button PASSED        [  1%]
tests/test_auth.py::test_lecturer_and_librarian_login_redirect PASSED    [  3%]
tests/test_auth.py::test_invalid_login_generic_error_and_no_self_register PASSED [  4%]
tests/test_auth.py::test_bruteforce_lockout_after_5_failed_attempts PASSED [  6%]
tests/test_auth.py::test_unauthenticated_access_blocked_and_html_redirects PASSED [  7%]
tests/test_auth.py::test_logout_requires_post_and_clears_session PASSED  [  9%]
tests/test_auth.py::test_open_redirect_prevented_on_login PASSED         [ 10%]
tests/test_auth.py::test_change_password_flow_and_validation PASSED      [ 12%]
tests/test_auth.py::test_security_headers_and_health_endpoint PASSED     [ 13%]
tests/test_auth.py::test_tt03_cannot_checkout_or_mutate_cn10_at_api_and_service PASSED [ 15%]
tests/test_auth.py::test_role_boundaries_student_and_accountant PASSED   [ 16%]
tests/test_borrow_return.py::test_checkout_student_and_lecturer_due_dates PASSED [ 18%]
tests/test_borrow_return.py::test_checkout_due_date_shifts_when_landing_on_sunday_or_holiday PASSED [ 20%]
tests/test_borrow_return.py::test_student_max_4_books_limit PASSED       [ 21%]
tests/test_borrow_return.py::test_lecturer_max_20_books_limit PASSED     [ 23%]
tests/test_borrow_return.py::test_checkout_invalid_codes_non_available_and_held_checks PASSED [ 24%]
tests/test_borrow_return.py::test_checkout_idempotency_prevents_double_loan PASSED [ 26%]
tests/test_borrow_return.py::test_student_cannot_renew_loan PASSED       [ 27%]
tests/test_borrow_return.py::test_lecturer_renew_once_plus_4_months_and_block_second_or_overdue PASSED [ 29%]
tests/test_borrow_return.py::test_lecturer_renew_blocked_when_reservation_waiting PASSED [ 30%]
tests/test_borrow_return.py::test_return_same_branch_invalid_barcode_and_double_return PASSED [ 32%]
tests/test_borrow_return.py::test_cross_branch_return_in_transit_and_no_extra_fee PASSED [ 33%]
tests/test_borrow_return.py::test_cross_branch_return_kept_for_waiting_reservation_at_return_branch PASSED [ 35%]
tests/test_borrow_return.py::test_offline_return_requires_valid_date_and_note PASSED [ 36%]
tests/test_borrow_return.py::test_desk_return_endpoint_handles_bad_date_format PASSED [ 38%]
tests/test_catalog_search.py::test_search_vietnamese_accentless_matches_accented PASSED [ 40%]
tests/test_catalog_search.py::test_search_partial_keyword_and_author PASSED [ 41%]
tests/test_catalog_search.py::test_search_isbn_with_and_without_hyphens PASSED [ 43%]
tests/test_catalog_search.py::test_search_available_count_across_5_copy_statuses PASSED [ 44%]
tests/test_catalog_search.py::test_search_branch_filter_and_sql_injection_safe PASSED [ 46%]
tests/test_catalog_search.py::test_search_performance_under_1_second PASSED [ 47%]
tests/test_catalog_search.py::test_books_page_renders_search_results PASSED [ 49%]
tests/test_catalog_search.py::test_dashboard_inventory_sum_and_branch_scoping PASSED [ 50%]
tests/test_catalog_search.py::test_add_book_and_copy_and_mark_lost_cor3 PASSED [ 52%]
tests/test_catalog_search.py::test_branches_page_shows_3_branches_map_and_partner PASSED [ 53%]
tests/test_fine_calculator.py::test_student_returned_before_or_on_due_date_is_zero PASSED [ 55%]
tests/test_fine_calculator.py::test_student_late_1_open_day PASSED       [ 56%]
tests/test_fine_calculator.py::test_student_late_5_and_99_open_days PASSED [ 58%]
tests/test_fine_calculator.py::test_student_fine_capped_at_200000[100] PASSED [ 60%]
tests/test_fine_calculator.py::test_student_fine_capped_at_200000[101] PASSED [ 61%]
tests/test_fine_calculator.py::test_student_fine_capped_at_200000[365] PASSED [ 63%]
tests/test_fine_calculator.py::test_lecturer_late_10_days_zero_vnd_deducts_thi_dua PASSED [ 64%]
tests/test_fine_calculator.py::test_lecturer_on_time_zero_and_no_violation PASSED [ 66%]
tests/test_fine_calculator.py::test_skip_thu_fri_holidays_wed_due_sat_return_is_1_late_day PASSED [ 67%]
tests/test_fine_calculator.py::test_all_days_after_due_are_closed_means_no_fine PASSED [ 69%]
tests/test_fine_calculator.py::test_callable_closed_days_skips_sunday_and_holidays PASSED [ 70%]
tests/test_fine_calculator.py::test_dynamic_policy_changes_fine_calculation PASSED [ 72%]
tests/test_fine_calculator.py::test_return_book_uses_return_branch_closed_weekday_cor1 PASSED [ 73%]
tests/test_fine_calculator.py::test_pay_fine_branch_scoping_and_audit_cor4 PASSED [ 75%]
tests/test_fine_calculator.py::test_accountant_export_fines_csv PASSED   [ 76%]
tests/test_reservations.py::test_reserve_local_available_sets_ready_and_3_day_expiry PASSED [ 78%]
tests/test_reservations.py::test_reserve_remote_available_creates_pending_transfer PASSED [ 80%]
tests/test_reservations.py::test_reserve_blocked_when_all_copies_on_loan_even_overdue PASSED [ 81%]
tests/test_reservations.py::test_duplicate_reservation_blocked PASSED    [ 83%]
tests/test_reservations.py::test_fifo_queue_when_lecturer_priority_disabled PASSED [ 84%]
tests/test_reservations.py::test_lecturer_priority_enabled_keeps_ready_and_fifo_within_role PASSED [ 86%]
tests/test_reservations.py::test_hold_expiry_after_3_days_releases_or_promotes_next PASSED [ 87%]
tests/test_reservations.py::test_cancel_reservation_and_owner_check PASSED [ 89%]
tests/test_reservations.py::test_admin_toggle_lecturer_priority_switch_and_audit PASSED [ 90%]
tests/test_transfers_ill.py::test_reservation_transfer_create_and_receive_flow PASSED [ 92%]
tests/test_transfers_ill.py::test_cross_branch_return_confirm_received_back_at_owner PASSED [ 93%]
tests/test_transfers_ill.py::test_keep_at_return_branch_with_and_without_waiting_hold_cor2 PASSED [ 95%]
tests/test_transfers_ill.py::test_ill_full_lifecycle_and_audit_log PASSED [ 96%]
tests/test_transfers_ill.py::test_ill_reject_requires_reason_and_invalid_jump_blocked PASSED [ 98%]
tests/test_transfers_ill.py::test_ill_paused_partner_and_branch_role_permissions_cor5 PASSED [100%]

============================= 65 passed in 40.69s =============================
```

Đối chiếu bộ hồi quy cũ `pytest tester -v`:
```text
============================= 27 passed in 21.50s =============================
```
