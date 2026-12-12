# Danh sách Tài khoản & Mật khẩu Đăng nhập Hệ thống

> **Lưu ý**: Đây là danh sách tài khoản giả lập của nhà trường được nạp tự động bởi `seed.py` phục vụ chạy thử, kiểm thử (`pytest`) và nghiệm thu (UAT). Không sử dụng mật khẩu mẫu này trên môi trường Production thật.

---

## 1. Mật khẩu mặc định
- **Mật khẩu chung cho toàn bộ tài khoản mẫu**: `123456`
- Sau khi đăng nhập, người dùng có thể tự đổi mật khẩu tại mục **Đổi mật khẩu** (`/change-password`).
- Xem thêm hướng dẫn xử lý khóa tài khoản (sai 5 lần khóa 5 phút) tại trang `/help` trong ứng dụng.

---

## 2. Bảng tài khoản chi tiết (14 tài khoản)

| STT | Mã đăng nhập | Mật khẩu | Họ và tên | Vai trò (`role`) | Chi nhánh | Quyền hạn chính |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `SV01` | `123456` | Nguyễn Văn An | `STUDENT` | Dùng chung | Tìm sách, đặt giữ chỗ khi `AVAILABLE`, xem sách mượn (**không** gia hạn), ILL |
| 2 | `SV02` | `123456` | Trần Thị Bình | `STUDENT` | Dùng chung | Như trên |
| 3 | `SV03` | `123456` | Lê Hoàng Cường | `STUDENT` | Dùng chung | Như trên |
| 4 | `SV04` | `123456` | Phạm Minh Dung | `STUDENT` | Dùng chung | Như trên (có sẵn 1 khoản phạt mẫu `10.000đ` để test thu phạt) |
| 5 | `SV05` | `123456` | Võ Thị Em | `STUDENT` | Dùng chung | Như trên |
| 6 | `GV01` | `123456` | TS. Đỗ Quang Hải | `LECTURER` | Dùng chung | Tìm sách, đặt giữ chỗ, gia hạn tối đa 1 lần (+4 tháng), ILL |
| 7 | `GV02` | `123456` | ThS. Ngô Thu Hà | `LECTURER` | Dùng chung | Như trên |
| 8 | `GV03` | `123456` | PGS. Huỳnh Thanh Tùng | `LECTURER` | Dùng chung | Như trên |
| 9 | `TT10` | `123456` | Thủ thư Quận 10 | `LIBRARIAN` | `CN10` | Mượn/trả tại quầy, điều chuyển, thu phạt, kiểm kê (chỉ thao tác `CN10`) |
| 10 | `TT03` | `123456` | Thủ thư Quận 3 | `LIBRARIAN` | `CN03` | Mượn/trả tại quầy, điều chuyển, thu phạt, kiểm kê (chỉ thao tác `CN03`) |
| 11 | `TTNB` | `123456` | Thủ thư Nhà Bè | `LIBRARIAN` | `CNNB` | Mượn/trả tại quầy, điều chuyển, thu phạt, kiểm kê (chỉ thao tác `CNNB`) |
| 12 | `KHO01` | `123456` | Quản lý kho | `INVENTORY` | Toàn hệ thống | Dashboard, kiểm kê tồn kho 5 trạng thái, thêm bản sách, báo thất lạc |
| 13 | `KT01` | `123456` | Kế toán thư viện | `ACCOUNTANT` | Toàn hệ thống | Dashboard, báo cáo tiền phạt & vi phạm, thu phạt, xuất CSV |
| 14 | `ADMIN` | `123456` | Quản trị viên Hệ thống | `ADMIN` | Toàn hệ thống | Toàn quyền: cấu hình `Policy`, công tắc ưu tiên GV (CR-2), lịch nghỉ, đối tác, `AuditLog` |

