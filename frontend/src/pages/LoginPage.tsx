import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { BookOpen, KeyRound, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { LanguageToggle } from '../components/Layout';

const DEMO_ACCOUNTS = [
  { code: 'SV01', role: 'STUDENT' },
  { code: 'SV04', role: 'STUDENT (Fine)' },
  { code: 'GV01', role: 'LECTURER' },
  { code: 'TT10', role: 'LIBRARIAN CN10' },
  { code: 'TT03', role: 'LIBRARIAN CN03' },
  { code: 'KHO01', role: 'INVENTORY' },
  { code: 'KT01', role: 'ACCOUNTANT' },
  { code: 'ADMIN', role: 'ADMIN' },
];

export const LoginPage: React.FC = () => {
  const { t } = useTranslation();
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
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: 'var(--bg-paper)' }}>
      <div style={{ padding: '16px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border-hairline)', background: 'var(--bg-surface)' }}>
        <div className="flex items-center gap-3">
          <span className="brand-emblem"><BookOpen size={18} /></span>
          <div>
            <div className="brand-title">{t('brand')}</div>
            <div className="brand-sub">{t('brandSub')}</div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/help" className="btn btn-sm">{t('nav.help')}</Link>
          <LanguageToggle />
        </div>
      </div>

      <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '32px 16px' }}>
        <div className="grid-2" style={{ maxWidth: 940, width: '100%', gap: 28, alignItems: 'stretch' }}>
          <section className="panel" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', borderTop: '4px solid var(--brand-oxford)' }}>
            <div>
              <div className="page-eyebrow">{t('login.eyebrow')}</div>
              <h1 style={{ fontSize: '1.85rem', marginBottom: 10 }}>{t('login.title')}</h1>
              <p className="text-secondary text-sm">{t('login.subtitle')}</p>

              <button type="button" className="btn btn-brass w-full mt-4" onClick={handleSSO}>
                <ShieldCheck size={16} /> {t('login.ssoButton')}
              </button>
              {ssoNote && <div className="alert alert-info mt-2 text-xs">{ssoNote}</div>}

              <div style={{ display: 'flex', alignItems: 'center', gap: 10, margin: '18px 0', color: 'var(--ink-muted)', fontSize: '0.76rem' }}>
                <span style={{ flex: 1, height: 1, background: 'var(--border-hairline)' }} />
                <span>{t('login.orLocal')}</span>
                <span style={{ flex: 1, height: 1, background: 'var(--border-hairline)' }} />
              </div>

              {error && <div className="alert alert-err mb-3">{error}</div>}

              <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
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
            </div>
            <div className="mt-4 text-xs text-muted">
              <Link to="/help">{t('login.helpLink')}</Link>
            </div>
          </section>

          <aside className="panel-subtle" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
            <div>
              <div className="page-eyebrow">Quick Access · Dev Seed</div>
              <h2 style={{ fontSize: '1.25rem', marginBottom: 12 }}>{t('login.demoTitle')}</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 8 }}>
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.code}
                    type="button"
                    className="btn"
                    style={{ flexDirection: 'column', alignItems: 'flex-start', padding: '9px 11px', gap: 2 }}
                    onClick={() => {
                      setUserCode(acc.code);
                      setPassword('123456');
                    }}
                  >
                    <span className="mono font-bold" style={{ color: 'var(--brand-oxford)' }}>{acc.code}</span>
                    <span className="text-xs text-muted">{acc.role}</span>
                  </button>
                ))}
              </div>
            </div>
            <div style={{ marginTop: 20, paddingTop: 14, borderTop: '1px solid var(--border-hairline)', fontSize: '0.78rem', color: 'var(--ink-secondary)' }}>
              <strong>LibrarySystem v2.0 Highlights:</strong>
              <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                <li>Hexagonal Architecture (Ports & Adapters)</li>
                <li>Hybrid Semantic Search (RRF) &amp; Lab 2 E-books</li>
                <li>60s Dynamic QR Card &amp; PWA Camera Scanner</li>
                <li>Least-Privilege (PoLP) AI Reading Assistant</li>
              </ul>
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
};
