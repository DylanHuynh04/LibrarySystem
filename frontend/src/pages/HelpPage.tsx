import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { ShieldCheck, BookOpen, Building2 } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { LanguageToggle } from '../components/Layout';

export const HelpPage: React.FC = () => {
  const { i18n, t } = useTranslation();
  const { user } = useAuth();
  const isEn = i18n.language.startsWith('en');
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiRequest('/api/v1/public/help').then(setData).catch(() => {});
  }, []);

  const content = (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">{isEn ? 'Public Help Center' : 'Trung tâm Hướng dẫn Công khai'}</div>
          <h1>{isEn ? 'Library Policies & Quick Guide' : 'Hướng dẫn Sử dụng & Chính sách Mượn'}</h1>
          <p className="page-desc">
            {isEn
              ? 'Official Request #2 print rules, Lab 2 e-book licensing, branch hours, and AI PoLP safety guarantees.'
              : 'Chính sách chính thức Request #2 (sách giấy), Lab 2 (e-books), giờ mở cửa 3 chi nhánh và ranh giới an toàn PoLP cho Trợ lý AI.'}
          </p>
        </div>
        {!user && (
          <div className="flex gap-2 items-center">
            <LanguageToggle />
            <Link to="/login" className="btn btn-primary">{t('login.submit')}</Link>
          </div>
        )}
      </div>

      {data && (
        <div className="grid-2">
          <div className="panel">
            <h2 className="flex items-center gap-2 mb-3"><BookOpen size={18} /> {isEn ? 'Print Books (Request #2)' : 'Sách giấy (Request #2)'}</h2>
            <div className="table-wrap">
              <table>
                <thead><tr><th>{isEn ? 'Rule' : 'Quy tắc'}</th><th>STUDENT</th><th>LECTURER</th></tr></thead>
                <tbody>
                  <tr><td>{isEn ? 'Loan duration' : 'Thời hạn'}</td><td className="mono">{data.policies.student_loan_months} mo</td><td className="mono">{data.policies.lecturer_loan_months} mo</td></tr>
                  <tr><td>{isEn ? 'Max concurrent' : 'Số cuốn tối đa'}</td><td className="mono">{data.policies.student_max_books}</td><td className="mono">{data.policies.lecturer_max_books}</td></tr>
                  <tr><td>{isEn ? 'Renewals' : 'Gia hạn'}</td><td className="mono">0</td><td className="mono">{data.policies.lecturer_max_renewals}</td></tr>
                  <tr><td>{isEn ? 'Fine / open day' : 'Phạt / ngày mở cửa'}</td><td className="mono">{data.policies.student_fine_per_day.toLocaleString()} VND (cap {data.policies.student_fine_cap.toLocaleString()})</td><td className="mono">0 VND</td></tr>
                  <tr><td>{isEn ? 'Points deducted' : 'Điểm trừ'}</td><td className="mono">-{data.policies.student_deduct_points} REN_LUYEN</td><td className="mono">-{data.policies.lecturer_deduct_points} THI_DUA</td></tr>
                  <tr><td>{isEn ? 'Hold window' : 'Giữ chỗ'}</td><td className="mono">{data.policies.hold_expiry_days}d</td><td className="mono">{data.policies.hold_expiry_days}d</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="panel">
            <h2 className="flex items-center gap-2 mb-3"><ShieldCheck size={18} /> {isEn ? 'E-books (Lab 2 — 24/7)' : 'Sách điện tử (Lab 2 — 24/7)'}</h2>
            <div className="table-wrap">
              <table>
                <thead><tr><th>{isEn ? 'Rule' : 'Quy tắc'}</th><th>STUDENT</th><th>LECTURER</th></tr></thead>
                <tbody>
                  <tr><td>{isEn ? 'Loan duration' : 'Thời hạn (24/7)'}</td><td className="mono">{data.policies.ebook_student_loan_days}d</td><td className="mono">{data.policies.ebook_lecturer_loan_days}d</td></tr>
                  <tr><td>{isEn ? 'Concurrent loans' : 'Mượn đồng thời'}</td><td className="mono">{data.policies.ebook_student_max_loans}</td><td className="mono">{data.policies.ebook_lecturer_max_loans}</td></tr>
                  <tr><td>{isEn ? 'Renewals' : 'Gia hạn'}</td><td className="mono">{data.policies.ebook_student_max_renewals}</td><td className="mono">{data.policies.ebook_lecturer_max_renewals}</td></tr>
                  <tr><td>{isEn ? 'Overdue fines' : 'Phạt trễ hạn'}</td><td className="mono">0 (auto-reclaim)</td><td className="mono">0 (auto-reclaim)</td></tr>
                  <tr><td>{isEn ? 'FIFO hold window' : 'Giữ license đầu hàng'}</td><td className="mono">{data.policies.ebook_hold_hours}h</td><td className="mono">{data.policies.ebook_hold_hours}h</td></tr>
                </tbody>
              </table>
            </div>
            <div className="alert alert-ok mt-3 text-xs">
              <span>
                <strong>AI PoLP:</strong>{' '}
                {isEn
                  ? 'The Reading Assistant only reads public README, policy views, and catalog metadata. It can never access private accounts, fines, audit logs, or write endpoints.'
                  : 'Trợ lý đọc AI chỉ đọc README, chính sách công khai và danh mục sách qua SQL views chỉ đọc. Không thể truy cập mật khẩu, tiền phạt người khác, audit_logs hay thao tác ghi.'}
              </span>
            </div>
          </div>
        </div>
      )}

      {data && (
        <div className="panel mt-4">
          <h2 className="flex items-center gap-2 mb-3"><Building2 size={18} /> {isEn ? 'Branches & Partner' : 'Chi nhánh & Đối tác'}</h2>
          <div className="grid-4">
            {data.branches.map((b: any) => (
              <div key={b.code} className="panel-subtle">
                <div className="mono font-bold" style={{ color: 'var(--brand-oxford)' }}>{b.code}</div>
                <div className="font-bold mt-2">{b.name}</div>
                <div className="text-xs text-secondary mt-2">{b.address}</div>
                <div className="text-xs text-muted mt-2">{b.opening_hours}</div>
                <div className="text-xs mono mt-2">{b.phone}</div>
              </div>
            ))}
            {data.partners.map((p: any) => (
              <div key={p.code} className="panel-subtle" style={{ borderColor: 'var(--accent-brass)' }}>
                <div className="mono font-bold" style={{ color: 'var(--accent-brass)' }}>PARTNER · {p.code}</div>
                <div className="font-bold mt-2">{p.name}</div>
                <div className="text-xs text-secondary mt-2">{p.address}</div>
                <div className="text-xs mono mt-2">{p.phone}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  if (user) return content;
  return <div className="main-container">{content}</div>;
};
