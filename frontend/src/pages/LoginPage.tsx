import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { KeyRound, Library, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { LanguageToggle } from '../components/Layout';

const DEMO_ACCOUNTS = [
  { code: 'SV01', role: 'STUDENT', scope: 'CN10 · CN03 · CNNB' },
  { code: 'SV04', role: 'STUDENT', scope: 'Unpaid fine (10k)' },
  { code: 'GV01', role: 'LECTURER', scope: 'Renew +4 mo' },
  { code: 'TT10', role: 'LIBRARIAN', scope: 'CN10' },
  { code: 'TT03', role: 'LIBRARIAN', scope: 'CN03' },
  { code: 'KHO01', role: 'INVENTORY', scope: 'All branches' },
  { code: 'KT01', role: 'ACCOUNTANT', scope: 'Fines & CSV' },
  { code: 'ADMIN', role: 'ADMIN', scope: 'Full system' },
];

export const LoginPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const [userCode, setUserCode] = useState('SV01');
  const [password, setPassword] = useState('123456');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [oidcInfo, setOidcInfo] = useState<{ configured: boolean; authorize_url?: string | null } | null>(null);
  const [ssoNote, setSsoNote] = useState('');

  useEffect(() => {
    if (user) {
      navigate(user.role === 'LIBRARIAN' ? '/desk' : user.role === 'ADMIN' ? '/analytics' : '/catalog');
    }
    apiRequest('/api/v1/auth/oidc/config').then(setOidcInfo).catch(() => {});
  }, [user, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const logged = await login(userCode, password);
      if (logged.role === 'LIBRARIAN') navigate('/desk');
      else if (logged.role === 'ADMIN' || logged.role === 'ACCOUNTANT' || logged.role === 'INVENTORY') navigate('/analytics');
      else navigate('/catalog');
    } catch (err: any) {
      setError(err.message || 'Login failed');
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
      {/* Left Architectural Oxford Folio */}
      <aside className="login-folio">
        <div>
          <div className="flex items-center gap-3" style={{ color: '#e6d3ad' }}>
            <Library size={20} />
            <span className="mono text-xs" style={{ letterSpacing: '0.14em', textTransform: 'uppercase' }}>
              {t('brand')} · v2.0
            </span>
          </div>
          <h1 style={{ marginTop: 48 }}>
            {isEn
              ? 'University Library & Digital Archive'
              : 'Hệ thống Thư viện Đa cơ sở & Lưu trữ Số'}
          </h1>
          <p style={{ marginTop: 20, maxWidth: '40ch', color: 'rgba(244, 240, 232, 0.78)', fontSize: '0.94rem', lineHeight: 1.65 }}>
            {isEn
              ? 'Unified OPAC discovery, Lab 2 e-book licensing, branch circulation, and least-privilege reference assistance across CN10, CN03, CNNB, and partner university ABC.'
              : 'Cổng tra cứu OPAC hợp nhất, tài nguyên E-book chuẩn Lab 2, lưu thông đa chi nhánh và trợ lý tra cứu PoLP trên CN10, CN03, CNNB cùng đối tác ĐH ABC.'}
          </p>
        </div>

        <div style={{ borderTop: '1px solid rgba(230, 211, 173, 0.25)', paddingTop: 20, fontSize: '0.78rem', color: 'rgba(244, 240, 232, 0.7)' }}>
          <div className="flex justify-between wrap gap-2">
            <span>Nhóm Bốn Cuốn Sách</span>
            <span className="mono">CN10 · CN03 · CNNB · ABC</span>
          </div>
        </div>
      </aside>

      {/* Right Unadorned Paper Auth Gate */}
      <main className="login-main">
        <div className="flex justify-between items-center" style={{ marginBottom: 40 }}>
          <Link to="/help" className="text-sm">{t('nav.help')}</Link>
          <LanguageToggle />
        </div>

        <div style={{ maxWidth: 420, width: '100%', margin: '0 auto', flex: 1 }}>
          <div className="page-eyebrow">{t('login.eyebrow')}</div>
          <h2 style={{ fontSize: '1.65rem', marginBottom: 8 }}>{t('login.title')}</h2>
          <p className="text-secondary text-sm mb-6">{t('login.subtitle')}</p>

          <button type="button" className="btn btn-brass w-full" onClick={handleSSO}>
            <ShieldCheck size={15} /> {t('login.ssoButton')}
          </button>
          {ssoNote && <div className="alert alert-info mt-2 text-xs">{ssoNote}</div>}

          <div style={{ display: 'flex', alignItems: 'center', gap: 12, margin: '22px 0', color: 'var(--ink-muted)', fontSize: '0.72rem', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
            <span style={{ flex: 1, height: 1, background: 'var(--border-hairline)' }} />
            <span>{t('login.orLocal')}</span>
            <span style={{ flex: 1, height: 1, background: 'var(--border-hairline)' }} />
          </div>

          {error && <div className="alert alert-err mb-4">{error}</div>}

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label className="label">{t('login.userCode')}</label>
              <input className="input mono" value={userCode} onChange={(e) => setUserCode(e.target.value)} required />
            </div>
            <div>
              <label className="label">{t('login.password')}</label>
              <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </div>
            <button type="submit" className="btn btn-primary w-full mt-2" disabled={loading}>
              <KeyRound size={15} /> {loading ? t('common.loading') : t('login.submit')}
            </button>
          </form>

          {/* Quiet Ruled Directory for Dev Seed Accounts (zero card clutter) */}
          <div className="section-rule">
            <div className="label mb-2">{t('login.demoTitle')}</div>
            <div className="table-wrap" style={{ borderTop: '1px solid var(--border-strong)' }}>
              <table>
                <tbody>
                  {DEMO_ACCOUNTS.map((acc) => (
                    <tr
                      key={acc.code}
                      style={{ cursor: 'pointer' }}
                      onClick={() => {
                        setUserCode(acc.code);
                        setPassword('123456');
                      }}
                    >
                      <td className="mono font-bold" style={{ padding: '7px 10px', color: 'var(--brand-oxford)' }}>{acc.code}</td>
                      <td className="mono text-xs text-secondary" style={{ padding: '7px 10px' }}>{acc.role}</td>
                      <td className="text-xs text-muted" style={{ padding: '7px 10px', textAlign: 'right' }}>{acc.scope}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};
