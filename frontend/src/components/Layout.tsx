import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  BarChart3,
  Bell,
  BookMarked,
  BookOpen,
  Building2,
  HelpCircle,
  KeyRound,
  LogOut,
  Moon,
  QrCode,
  Repeat,
  Shield,
  Sparkles,
  Sun,
  Tablet,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { AIAssistantDrawer } from './AIAssistantDrawer';

export const LanguageToggle: React.FC = () => {
  const { i18n } = useTranslation();
  const { user } = useAuth();
  const current = i18n.language.startsWith('en') ? 'en' : 'vi';

  const switchLang = async (lang: 'vi' | 'en') => {
    i18n.changeLanguage(lang);
    localStorage.setItem('lib_lang', lang);
    if (user) {
      try {
        await apiRequest('/api/v1/auth/language', {
          method: 'PATCH',
          body: JSON.stringify({ language: lang }),
        });
      } catch {
        /* ignore */
      }
    }
  };

  return (
    <div className="lang-toggle" role="group" aria-label="Language switch">
      <button className={`lang-btn ${current === 'vi' ? 'active' : ''}`} onClick={() => switchLang('vi')}>
        VI
      </button>
      <button className={`lang-btn ${current === 'en' ? 'active' : ''}`} onClick={() => switchLang('en')}>
        EN
      </button>
    </div>
  );
};

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { user, theme, toggleTheme, logout, unreadCount } = useAuth();
  const navigate = useNavigate();
  const [aiOpen, setAiOpen] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);
  const [oldPw, setOldPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [pwMsg, setPwMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const isStaff = user && ['LIBRARIAN', 'INVENTORY', 'ACCOUNTANT', 'ADMIN'].includes(user.role);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwMsg(null);
    try {
      await apiRequest('/api/v1/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ old_password: oldPw, new_password: newPw }),
      });
      setPwMsg({ type: 'ok', text: isEn ? 'Password updated successfully.' : 'Đổi mật khẩu thành công.' });
      setOldPw('');
      setNewPw('');
    } catch (err: any) {
      setPwMsg({ type: 'err', text: err.message });
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <header className="app-header">
        <div className="header-inner">
          <Link to={user ? '/catalog' : '/login'} className="brand-link">
            <span className="brand-emblem">
              <BookOpen size={18} />
            </span>
            <span>
              <div className="brand-title">{t('brand')}</div>
              <div className="brand-sub">{t('brandSub')}</div>
            </span>
          </Link>

          {user && (
            <nav className="nav-links" aria-label="Primary navigation">
              <NavLink to="/catalog" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                <BookOpen size={15} /> {t('nav.catalog')}
              </NavLink>
              <NavLink to="/ebooks" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                <Tablet size={15} /> {t('nav.ebooks')}
              </NavLink>
              {['STUDENT', 'LECTURER'].includes(user.role) && (
                <NavLink to="/my-loans" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                  <BookMarked size={15} /> {t('nav.myLoans')}
                </NavLink>
              )}
              <NavLink to="/scanner" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                <QrCode size={15} /> {t('nav.scanner')}
              </NavLink>
              <NavLink to="/ill" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                <Repeat size={15} /> {t('nav.ill')}
              </NavLink>
              {user.role === 'LIBRARIAN' && (
                <NavLink to="/desk" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                  <BookMarked size={15} /> {t('nav.desk')}
                </NavLink>
              )}
              {isStaff && (
                <>
                  <NavLink to="/inventory" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                    <Building2 size={15} /> {t('nav.inventory')}
                  </NavLink>
                  <NavLink to="/analytics" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                    <BarChart3 size={15} /> {t('nav.analytics')}
                  </NavLink>
                </>
              )}
              {user.role === 'ADMIN' && (
                <NavLink to="/admin" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                  <Shield size={15} /> {t('nav.admin')}
                </NavLink>
              )}
              <NavLink to="/help" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                <HelpCircle size={15} /> {t('nav.help')}
              </NavLink>
            </nav>
          )}

          <div className="header-actions">
            <LanguageToggle />
            <button
              className="btn btn-icon"
              onClick={toggleTheme}
              title={theme === 'dark' ? t('common.lightMode') : t('common.darkMode')}
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            {user && (
              <>
                <button className="btn btn-sm btn-brass" onClick={() => setAiOpen(true)}>
                  <Sparkles size={14} /> <span>{t('nav.assistant')}</span>
                </button>
                <Link to="/notifications" className="btn btn-icon bell-wrap" aria-label="Notifications">
                  <Bell size={16} />
                  {unreadCount > 0 && <span className="bell-badge">{unreadCount}</span>}
                </Link>
                <button
                  className="badge badge-neutral"
                  style={{ border: '1px solid var(--border-strong)', cursor: 'pointer' }}
                  onClick={() => {
                    setPwMsg(null);
                    setPwOpen(true);
                  }}
                  title={`${user.full_name} (${user.role}) — ${isEn ? 'Change password' : 'Đổi mật khẩu'}`}
                >
                  <KeyRound size={11} />
                  {user.user_code}
                  {user.branch_code ? ` · ${user.branch_code}` : ''}
                </button>
                <button className="btn btn-icon" onClick={handleLogout} title={t('nav.logout')} aria-label={t('nav.logout')}>
                  <LogOut size={15} />
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="main-container" style={{ flex: 1 }}>
        {children}
      </main>

      <footer
        style={{
          borderTop: '1px solid var(--border-hairline)',
          background: 'var(--bg-surface)',
          padding: '16px 20px',
          fontSize: '0.78rem',
          color: 'var(--ink-muted)',
          textAlign: 'center',
        }}
      >
        LibrarySystem v2.0 — Nhóm Bốn Cuốn Sách · Hexagonal Architecture (FastAPI + React) · National Library Design (impeccable) · PoLP AI Assistant
      </footer>

      {user && <AIAssistantDrawer open={aiOpen} onClose={() => setAiOpen(false)} />}

      {pwOpen && (
        <div className="overlay-center" onClick={() => setPwOpen(false)}>
          <div className="modal-panel" style={{ maxWidth: 420 }} onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-3">
              <h3 className="flex items-center gap-2">
                <KeyRound size={17} /> {isEn ? 'Change Password' : 'Đổi mật khẩu'}
              </h3>
              <button className="btn btn-icon" onClick={() => setPwOpen(false)} aria-label={t('common.close')}>
                <X size={15} />
              </button>
            </div>
            {pwMsg && <div className={`alert ${pwMsg.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-3`}>{pwMsg.text}</div>}
            <form onSubmit={handleChangePassword} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div>
                <label className="label">{isEn ? 'Current password' : 'Mật khẩu hiện tại'}</label>
                <input className="input" type="password" value={oldPw} onChange={(e) => setOldPw(e.target.value)} required />
              </div>
              <div>
                <label className="label">{isEn ? 'New password (min 6 chars)' : 'Mật khẩu mới (tối thiểu 6 ký tự)'}</label>
                <input className="input" type="password" value={newPw} onChange={(e) => setNewPw(e.target.value)} minLength={6} required />
              </div>
              <div className="flex gap-2 mt-2">
                <button type="submit" className="btn btn-primary">{t('common.save')}</button>
                <button type="button" className="btn" onClick={() => setPwOpen(false)}>{t('common.cancel')}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
