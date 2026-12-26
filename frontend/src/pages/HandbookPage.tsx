import React from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { BookMarked, BookOpen, KeyRound, QrCode, Repeat, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { LanguageToggle } from '../components/Layout';

const DEFAULT_ACCOUNTS = [
  { code: 'SV01 – SV05', role: 'STUDENT', scopeVi: 'Bạn đọc sinh viên (tối đa 4 cuốn, 1 tháng)', scopeEn: 'Student readers (max 4 books, 1 mo)' },
  { code: 'GV01 – GV03', role: 'LECTURER', scopeVi: 'Giảng viên (tối đa 20 cuốn, 4 tháng, gia hạn 1 lần)', scopeEn: 'Lecturers (max 20 books, 4 mo, 1 renew)' },
  { code: 'TT10', role: 'LIBRARIAN', scopeVi: 'Thủ thư Chi nhánh Quận 10 (CN10)', scopeEn: 'Librarian — District 10 (CN10)' },
  { code: 'TT03', role: 'LIBRARIAN', scopeVi: 'Thủ thư Chi nhánh Quận 3 (CN03)', scopeEn: 'Librarian — District 3 (CN03)' },
  { code: 'TTNB', role: 'LIBRARIAN', scopeVi: 'Thủ thư Chi nhánh Nhà Bè (CNNB)', scopeEn: 'Librarian — Nha Be (CNNB)' },
  { code: 'KHO01', role: 'INVENTORY', scopeVi: 'Quản lý kho toàn hệ thống', scopeEn: 'System-wide inventory manager' },
  { code: 'KT01', role: 'ACCOUNTANT', scopeVi: 'Kế toán tiền phạt & xuất CSV', scopeEn: 'Accountant — fines & CSV export' },
  { code: 'ADMIN', role: 'ADMIN', scopeVi: 'Quản trị toàn hệ thống, chính sách & AuditLog', scopeEn: 'Full system admin, policies & AuditLog' },
];

export const HandbookPage: React.FC = () => {
  const { i18n, t } = useTranslation();
  const { user } = useAuth();
  const isEn = i18n.language.startsWith('en');

  const content = (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">{isEn ? 'Student & Reader Guide' : 'Sổ tay Hướng dẫn Sinh viên'}</div>
          <h1>{isEn ? 'Library Reader Handbook' : 'Sổ tay Sử dụng Thư viện Đa cơ sở'}</h1>
          <p className="page-desc">
            {isEn
              ? 'Step-by-step instructions for university readers: account creation & security, print borrowing, e-books, dynamic QR card, and inter-library loans.'
              : 'Hướng dẫn từng bước cho sinh viên và giảng viên: tạo & bảo mật tài khoản, mượn trả sách giấy, e-books, thẻ QR động và mượn liên thư viện.'}
          </p>
        </div>
        {!user && (
          <div className="flex gap-2 items-center wrap">
            <LanguageToggle />
            <Link to="/help" className="btn">{t('login.helpLink')}</Link>
            <Link to="/login" className="btn btn-primary">{t('login.submit')}</Link>
          </div>
        )}
      </div>

      <div className="grid-2 mb-6">
        <section className="panel">
          <h2 className="flex items-center gap-2 mb-3">
            <ShieldCheck size={17} /> {isEn ? '1. Account & Password Security' : '1. Tài khoản & Bảo mật'}
          </h2>
          <ul style={{ paddingLeft: 18, lineHeight: 1.75 }} className="text-sm text-secondary">
            <li>
              {isEn
                ? 'Sign in with your university ID (student/lecturer code) or institutional SSO.'
                : 'Đăng nhập bằng mã sinh viên / giảng viên hoặc cổng SSO của trường.'}
            </li>
            <li>
              {isEn
                ? 'New readers can create an account linked to their @school.edu.vn email from the login page.'
                : 'Bạn đọc mới có thể tự tạo tài khoản liên kết với email trường (@school.edu.vn) ngay tại trang đăng nhập.'}
            </li>
            <li>
              {isEn
                ? 'Change your initial password immediately using the key icon in the top header.'
                : 'Đổi mật khẩu ngay sau lần đăng nhập đầu tiên qua biểu tượng chìa khóa trên thanh tiêu đề.'}
            </li>
            <li>
              {isEn
                ? 'After 5 consecutive failed attempts, the account is temporarily locked for 5 minutes.'
                : 'Nhập sai quá 5 lần liên tiếp sẽ tạm khóa 5 phút để bảo vệ tài khoản.'}
            </li>
          </ul>
        </section>

        <section className="panel">
          <h2 className="flex items-center gap-2 mb-3">
            <QrCode size={17} /> {isEn ? '2. Dynamic QR Reader Card' : '2. Thẻ bạn đọc QR động'}
          </h2>
          <ul style={{ paddingLeft: 18, lineHeight: 1.75 }} className="text-sm text-secondary">
            <li>
              {isEn
                ? 'Open "My Loans" to view your rotating 60-second QR token when checking out at the desk.'
                : 'Mở mục "Sách của tôi" để xuất trình mã QR xoay vòng mỗi 60 giây khi làm thủ tục tại quầy.'}
            </li>
            <li>
              {isEn
                ? 'Do not screenshot or share your QR token; expired tokens are rejected at the circulation desk.'
                : 'Không chụp màn hình hoặc chia sẻ mã QR; mã hết hạn sẽ bị từ chối tại quầy.'}
            </li>
          </ul>
        </section>
      </div>

      <div className="grid-2 mb-6">
        <section className="panel">
          <h2 className="flex items-center gap-2 mb-3">
            <BookOpen size={17} /> {isEn ? '3. Print Books & Holds' : '3. Mượn, Trả & Đặt giữ chỗ sách giấy'}
          </h2>
          <ul style={{ paddingLeft: 18, lineHeight: 1.75 }} className="text-sm text-secondary">
            <li>
              {isEn
                ? 'Search across CN10, CN03, and CNNB in OPAC. Holds can only be placed when an AVAILABLE copy exists.'
                : 'Tra cứu trên 3 chi nhánh CN10, CN03, CNNB tại OPAC. Chỉ đặt giữ chỗ khi có bản Khả dụng.'}
            </li>
            <li>
              {isEn
                ? 'Pick up held books within 3 days. Cross-branch returns are supported at any campus desk.'
                : 'Nhận sách giữ chỗ trong vòng 3 ngày. Hỗ trợ trả sách tại bất kỳ chi nhánh nào.'}
            </li>
            <li>
              {isEn
                ? 'Overdue print books incur fines counted only on branch open days (excluding holidays & closed weekdays).'
                : 'Trả trễ sách giấy chỉ tính phạt trên số ngày thư viện mở cửa (trừ ngày lễ & ngày đóng cửa).'}
            </li>
          </ul>
        </section>

        <section className="panel">
          <h2 className="flex items-center gap-2 mb-3">
            <BookMarked size={17} /> {isEn ? '4. E-books & Inter-Library Loan (ILL)' : '4. E-books & Liên thư viện (ILL)'}
          </h2>
          <ul style={{ paddingLeft: 18, lineHeight: 1.75 }} className="text-sm text-secondary">
            <li>
              {isEn
                ? 'E-books operate 24/7 with automatic reclamation and zero overdue fines.'
                : 'E-books hoạt động 24/7, tự động thu hồi khi hết hạn và không phát sinh tiền phạt.'}
            </li>
            <li>
              {isEn
                ? 'When all e-book licenses are in use, join the 24-hour FIFO waitlist.'
                : 'Khi hết license E-book, bạn đọc có thể xếp hàng chờ FIFO 24 giờ.'}
            </li>
            <li>
              <span className="inline-flex items-center gap-1">
                <Repeat size={13} />{' '}
                {isEn
                  ? 'Submit ILL requests for titles from partner University ABC when unavailable locally.'
                  : 'Gửi yêu cầu mượn liên thư viện (ILL) tới ĐH ABC khi sách chưa có tại trường.'}
              </span>
            </li>
          </ul>
        </section>
      </div>

      <section className="section-rule mb-6">
        <div className="flex justify-between items-center wrap gap-2 mb-3">
          <h2 className="flex items-center gap-2">
            <KeyRound size={17} />{' '}
            {isEn ? '5. Default Issued Accounts (Onboarding & Sandbox)' : '5. Danh mục Tài khoản & Mật khẩu Mặc định'}
          </h2>
          <span className="mono text-xs" style={{ color: 'var(--accent-brass)', fontWeight: 600 }}>
            {isEn ? 'Default password: ' : 'Mật khẩu mặc định: '}
            <code style={{ padding: '2px 6px', background: 'var(--bg-well)', border: '1px solid var(--border-hairline)' }}>123456</code>
          </span>
        </div>
        <p className="text-xs text-secondary mb-3">
          {isEn
            ? 'For security, passwords are never shown on the sign-in screen. Please change your default password immediately after first login.'
            : 'Vì lý do bảo mật, màn hình đăng nhập không hiển thị mật khẩu. Vui lòng đổi mật khẩu ngay sau lần đăng nhập đầu tiên.'}
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>{isEn ? 'Account Code' : 'Mã tài khoản'}</th>
                <th>{isEn ? 'Role' : 'Vai trò'}</th>
                <th>{isEn ? 'Default Password' : 'Mật khẩu mặc định'}</th>
                <th>{isEn ? 'Scope & Privileges' : 'Phạm vi & Quyền hạn'}</th>
              </tr>
            </thead>
            <tbody>
              {DEFAULT_ACCOUNTS.map((acc) => (
                <tr key={acc.code}>
                  <td className="mono font-bold" style={{ color: 'var(--brand-oxford)' }}>{acc.code}</td>
                  <td className="mono text-xs">{acc.role}</td>
                  <td className="mono text-xs">123456</td>
                  <td className="text-sm text-secondary">{isEn ? acc.scopeEn : acc.scopeVi}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="alert alert-info text-sm">
        <span>
          {isEn
            ? 'For exact loan quotas, fine rates, and campus opening hours, see the '
            : 'Để xem hạn mức số cuốn, mức phạt và giờ mở cửa chi tiết từng chi nhánh, xem trang '}
          <Link to="/help" style={{ fontWeight: 600 }}>{isEn ? 'Policies & Branch Hours' : 'Chính sách & Giờ mở cửa'}</Link>.
        </span>
      </div>
    </div>
  );

  if (user) return content;
  return <div className="main-container">{content}</div>;
};
