import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { BookOpen, KeyRound, Library, ShieldCheck, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { LanguageToggle } from '../components/Layout';

export const LoginPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { login, register, user } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [userCode, setUserCode] = useState('');
  const [password, setPassword] = useState('');

  // University-linked account registration
  const [regCode, setRegCode] = useState('');
  const [regName, setRegName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regPhone, setRegPhone] = useState('');
  const [regRole, setRegRole] = useState<'STUDENT' | 'LECTURER'>('STUDENT');
  const [regPassword, setRegPassword] = useState('');

  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [oidcInfo, setOidcInfo] = useState<{ configured: boolean; authorize_url?: string | null } | null>(null);
  const [ssoNote, setSsoNote] = useState('');

  useEffect(() => {
    if (user) {
      navigate(user.role === 'LIBRARIAN' ? '/desk' : ['ADMIN', 'ACCOUNTANT', 'INVENTORY'].includes(user.role) ? '/analytics' : '/catalog');
    }
    apiRequest('/api/v1/auth/oidc/config').then(setOidcInfo).catch(() => {});
  }, [user, navigate]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const logged = await login(userCode.trim(), password);
      if (logged.role === 'LIBRARIAN') navigate('/desk');
      else if (['ADMIN', 'ACCOUNTANT', 'INVENTORY'].includes(logged.role)) navigate('/analytics');
      else navigate('/catalog');
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await register({
        user_code: regCode.trim().toUpperCase(),
        full_name: regName.trim(),
        email: regEmail.trim(),
        phone: regPhone.trim() || undefined,
        role: regRole,
        password: regPassword,
      });
      navigate('/catalog');
    } catch (err: any) {
      setError(err.message || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSSO = () => {
    if (oidcInfo?.configured && oidcInfo.authorize_url) {
      window.location.href = oidcInfo.authorize_url;
    } else {
      setSsoNote(t('login.ssoNotConfigured'));
    }
  };

  return (
    <div className="login-shell">
      <aside className="login-folio">
        <div className="folio-ornament" aria-hidden="true">
          <svg viewBox="0 0 360 280" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M20 260H340" stroke="currentColor" strokeWidth="1" />
            <path d="M40 245H320" stroke="currentColor" strokeWidth="0.6" />
            <path d="M60 95L180 28L300 95H60Z" stroke="currentColor" strokeWidth="1" />
            <path d="M84 95L180 42L276 95" stroke="currentColor" strokeWidth="0.6" />
            <line x1="80" y1="102" x2="80" y2="245" stroke="currentColor" strokeWidth="1" />
            <line x1="130" y1="102" x2="130" y2="245" stroke="currentColor" strokeWidth="1" />
            <line x1="180" y1="102" x2="180" y2="245" stroke="currentColor" strokeWidth="1" />
            <line x1="230" y1="102" x2="230" y2="245" stroke="currentColor" strokeWidth="1" />
            <line x1="280" y1="102" x2="280" y2="245" stroke="currentColor" strokeWidth="1" />
            <circle cx="180" cy="70" r="10" stroke="currentColor" strokeWidth="0.8" />
          </svg>
        </div>

        <div style={{ position: 'relative', zIndex: 1 }}>
          <div className="flex items-center gap-3" style={{ color: '#e8d4ab' }}>
            <span className="folio-seal">
              <Library size={17} />
            </span>
            <span className="mono text-xs" style={{ letterSpacing: '0.16em', textTransform: 'uppercase' }}>
              {t('brand')} · National Archive
            </span>
          </div>

          <p className="folio-motto" style={{ marginTop: 44 }}>
            {isEn ? 'Sanctuary of Knowledge · Est. Multi-Campus' : 'Điện Tri Thức · Thư viện Quốc gia Đa cơ sở'}
          </p>
          <h1 style={{ marginTop: 12 }}>
            {isEn
              ? 'University Library & Digital Archive'
              : 'Hệ thống Thư viện Đa cơ sở & Lưu trữ Số'}
          </h1>
          <div className="folio-rule" />
          <p style={{ maxWidth: '40ch', color: 'rgba(244, 240, 232, 0.82)', fontSize: '0.94rem', lineHeight: 1.7 }}>
            {isEn
              ? 'A calm, dignified reading portal uniting OPAC discovery, licensed e-books, inter-campus circulation, and verified reference assistance.'
              : 'Không gian đọc trang nghiêm hợp nhất tra cứu OPAC, kho E-book bản quyền, lưu thông đa chi nhánh và trợ lý tri thức có kiểm chứng.'}
          </p>
        </div>

        <div style={{ position: 'relative', zIndex: 1, borderTop: '1px solid rgba(232, 212, 171, 0.25)', paddingTop: 20, fontSize: '0.76rem', color: 'rgba(244, 240, 232, 0.72)' }}>
          <div className="flex justify-between wrap gap-2">
            <span>Nhóm Bốn Cuốn Sách</span>
            <span className="mono" style={{ letterSpacing: '0.08em' }}>CN10 · CN03 · CNNB · ABC</span>
          </div>
        </div>
      </aside>

      <main className="login-main">
        <div className="flex justify-between items-center wrap gap-2" style={{ marginBottom: 32 }}>
          <div className="flex gap-4 items-center">
            <Link to="/handbook" className="text-sm flex items-center gap-1" style={{ fontWeight: 600 }}>
              <BookOpen size={14} /> {t('login.handbookLink')}
            </Link>
            <Link to="/help" className="text-sm text-secondary">{t('login.helpLink')}</Link>
          </div>
          <LanguageToggle />
        </div>

        <div style={{ maxWidth: 440, width: '100%', margin: '0 auto', flex: 1 }}>
          <div className="page-eyebrow">{t('login.eyebrow')}</div>
          <h2 style={{ fontSize: '1.75rem', marginBottom: 8 }}>
            {mode === 'login' ? t('login.title') : (isEn ? 'Create University Account' : 'Tạo Tài khoản Liên kết Trường')}
          </h2>
          <p className="text-secondary text-sm mb-4">
            {mode === 'login'
              ? t('login.subtitle')
              : (isEn
                ? 'Register with your university @ou.edu.vn email or a regular @gmail.com address to access OPAC, holds, and e-books.'
                : 'Đăng ký bằng email trường (@ou.edu.vn) hoặc Gmail bình thường (@gmail.com) để tra cứu OPAC, đặt giữ chỗ và đọc E-book.')}
          </p>

          <div className="tabs mb-4">
            <button
              type="button"
              className={`tab-btn ${mode === 'login' ? 'active' : ''}`}
              onClick={() => { setMode('login'); setError(''); }}
            >
              {isEn ? 'Sign in' : 'Đăng nhập'}
            </button>
            <button
              type="button"
              className={`tab-btn ${mode === 'register' ? 'active' : ''}`}
              onClick={() => { setMode('register'); setError(''); }}
            >
              {isEn ? 'Create / Link Account' : 'Tạo / Liên kết Tài khoản'}
            </button>
          </div>

          <button type="button" className="btn btn-brass w-full" onClick={handleSSO}>
            <ShieldCheck size={15} /> {t('login.ssoButton')}
          </button>
          {ssoNote && <div className="alert alert-info mt-2 text-xs">{ssoNote}</div>}

          <div style={{ display: 'flex', alignItems: 'center', gap: 12, margin: '20px 0', color: 'var(--ink-muted)', fontSize: '0.72rem', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
            <span style={{ flex: 1, height: 1, background: 'var(--border-hairline)' }} />
            <span>{mode === 'login' ? t('login.orLocal') : (isEn ? 'or register with @ou.edu.vn / @gmail.com' : 'hoặc đăng ký @ou.edu.vn / @gmail.com')}</span>
            <span style={{ flex: 1, height: 1, background: 'var(--border-hairline)' }} />
          </div>

          {error && <div className="alert alert-err mb-4">{error}</div>}

          {mode === 'login' ? (
            <form onSubmit={handleLogin} autoComplete="off" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div>
                <label className="label" htmlFor="login-user-code">{t('login.userCode')}</label>
                <input
                  id="login-user-code"
                  className="input mono"
                  value={userCode}
                  onChange={(e) => setUserCode(e.target.value)}
                  placeholder={isEn ? 'e.g., SV01' : 'VD: SV01'}
                  autoComplete="username"
                  required
                />
              </div>
              <div>
                <label className="label" htmlFor="login-password">{t('login.password')}</label>
                <input
                  id="login-password"
                  className="input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary w-full mt-2" disabled={loading}>
                <KeyRound size={15} /> {loading ? t('common.loading') : t('login.submit')}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} autoComplete="off" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div className="grid-2" style={{ gap: 12 }}>
                <div>
                  <label className="label">{isEn ? 'Student / Lecturer ID' : 'Mã SV / GV'}</label>
                  <input className="input mono" value={regCode} onChange={(e) => setRegCode(e.target.value)} placeholder="SV09" required />
                </div>
                <div>
                  <label className="label">{isEn ? 'Role' : 'Vai trò'}</label>
                  <select className="select" value={regRole} onChange={(e) => setRegRole(e.target.value as 'STUDENT' | 'LECTURER')}>
                    <option value="STUDENT">{isEn ? 'Student' : 'Sinh viên'}</option>
                    <option value="LECTURER">{isEn ? 'Lecturer' : 'Giảng viên'}</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="label">{isEn ? 'Full name' : 'Họ và tên'}</label>
                <input className="input" value={regName} onChange={(e) => setRegName(e.target.value)} placeholder={isEn ? 'Nguyen Minh Thu' : 'Nguyễn Minh Thư'} required />
              </div>
              <div>
                <label className="label">{isEn ? 'University email or Gmail' : 'Email trường (@ou.edu.vn) hoặc Gmail'}</label>
                <input className="input mono" type="email" value={regEmail} onChange={(e) => setRegEmail(e.target.value)} placeholder="sv09@ou.edu.vn" required />
              </div>
              <div className="grid-2" style={{ gap: 12 }}>
                <div>
                  <label className="label">{isEn ? 'Phone (optional)' : 'SĐT (tùy chọn)'}</label>
                  <input className="input mono" value={regPhone} onChange={(e) => setRegPhone(e.target.value)} placeholder="090..." />
                </div>
                <div>
                  <label className="label">{t('login.password')}</label>
                  <input className="input" type="password" value={regPassword} onChange={(e) => setRegPassword(e.target.value)} minLength={6} required />
                </div>
              </div>
              <button type="submit" className="btn btn-primary w-full mt-2" disabled={loading}>
                <UserPlus size={15} /> {loading ? t('common.loading') : (isEn ? 'Create & Sign in' : 'Tạo tài khoản & Đăng nhập')}
              </button>
            </form>
          )}

          <div className="section-rule text-xs text-secondary">
            {isEn ? (
              <span>Need the reader guide or default onboarding accounts? Open the <Link to="/handbook" style={{ fontWeight: 600 }}>Student Handbook</Link>.</span>
            ) : (
              <span>Cần xem hướng dẫn sử dụng hoặc danh mục tài khoản mặc định? Mở <Link to="/handbook" style={{ fontWeight: 600 }}>Sổ tay hướng dẫn Sinh viên</Link>.</span>
            )}
          </div>
        </div>
      </main>
    </div>
  );
};
