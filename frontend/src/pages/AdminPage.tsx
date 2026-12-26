import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X } from 'lucide-react';
import { apiRequest, formatDateTimeLocal } from '../lib/api';
import { StatusBadge } from '../components/StatusBadge';

export const AdminPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const [tab, setTab] = useState<'policies' | 'holidays' | 'partners' | 'users' | 'audit'>('policies');
  const [settings, setSettings] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [holForm, setHolForm] = useState({ branch_code: 'CN10', holiday_date: '2026-12-25', reason: '' });
  const [userForm, setUserForm] = useState({
    user_code: '',
    full_name: '',
    email: '',
    password: '',
    role: 'STUDENT',
    branch_code: 'CN10',
  });
  const [editingPolicyKey, setEditingPolicyKey] = useState<string | null>(null);
  const [editingPolicyVal, setEditingPolicyVal] = useState('');
  const [auditFilter, setAuditFilter] = useState('');
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = useCallback(async () => {
    const [st, lg] = await Promise.all([
      apiRequest('/api/v1/admin/settings'),
      apiRequest('/api/v1/admin/audit-logs?limit=80'),
    ]);
    setSettings(st);
    setLogs(lg);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const updatePolicy = async (key: string, value: string) => {
    setFlash(null);
    try {
      await apiRequest('/api/v1/admin/policies', { method: 'PUT', body: JSON.stringify({ key, value }) });
      setFlash({ type: 'ok', text: `Updated ${key} = ${value}` });
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const addHoliday = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    try {
      await apiRequest('/api/v1/admin/holidays', { method: 'POST', body: JSON.stringify(holForm) });
      setFlash({ type: 'ok', text: 'Holiday added' });
      setHolForm({ ...holForm, reason: '' });
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  if (!settings) return <div className="text-muted">{t('common.loading')}</div>;

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">{t('admin.eyebrow')} · AUTH_MODE={settings.auth_mode}</div>
          <h1>{t('admin.title')}</h1>
        </div>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      <div className="tabs">
        {(['policies', 'holidays', 'partners', 'users', 'audit'] as const).map((key) => (
          <button key={key} className={`tab-btn ${tab === key ? 'active' : ''}`} onClick={() => setTab(key)}>
            {t(`admin.tabs.${key}`)}
          </button>
        ))}
      </div>

      {tab === 'policies' && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Key</th><th>Description</th><th>Value</th><th></th></tr></thead>
            <tbody>
              {settings.policies.map((p: any) => (
                <tr key={p.key}>
                  <td className="mono font-bold">{p.key}</td>
                  <td className="text-sm">{isEn ? p.description_en : p.description}</td>
                  <td>
                    {editingPolicyKey === p.key ? (
                      <input
                        className="input mono"
                        style={{ maxWidth: 110, padding: '4px 8px' }}
                        value={editingPolicyVal}
                        onChange={(e) => setEditingPolicyVal(e.target.value)}
                        autoFocus
                      />
                    ) : (
                      <span className="badge badge-brass mono">{p.value}</span>
                    )}
                  </td>
                  <td>
                    {p.key === 'lecturer_priority_enabled' ? (
                      <button className="btn btn-sm btn-primary" onClick={() => updatePolicy(p.key, p.value === 'true' ? 'false' : 'true')}>
                        Toggle ({p.value === 'true' ? 'ON → OFF' : 'OFF → ON'})
                      </button>
                    ) : editingPolicyKey === p.key ? (
                      <div className="flex gap-2">
                        <button
                          className="btn btn-sm btn-primary"
                          onClick={async () => {
                            await updatePolicy(p.key, editingPolicyVal);
                            setEditingPolicyKey(null);
                          }}
                        >
                          {t('common.save')}
                        </button>
                        <button className="btn btn-sm" onClick={() => setEditingPolicyKey(null)}>
                          {t('common.cancel')}
                        </button>
                      </div>
                    ) : (
                      <button
                        className="btn btn-sm"
                        onClick={() => {
                          setEditingPolicyKey(p.key);
                          setEditingPolicyVal(p.value);
                        }}
                      >
                        {isEn ? 'Edit' : 'Sửa'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'holidays' && (
        <div>
          <form className="panel mb-4 flex gap-2 wrap items-center" onSubmit={addHoliday}>
            <select className="select" style={{ maxWidth: 120 }} value={holForm.branch_code} onChange={(e) => setHolForm({ ...holForm, branch_code: e.target.value })}>
              <option value="CN10">CN10</option><option value="CN03">CN03</option><option value="CNNB">CNNB</option>
            </select>
            <input className="input" style={{ maxWidth: 170 }} type="date" value={holForm.holiday_date} onChange={(e) => setHolForm({ ...holForm, holiday_date: e.target.value })} required />
            <input className="input" style={{ maxWidth: 280 }} placeholder="Reason" value={holForm.reason} onChange={(e) => setHolForm({ ...holForm, reason: e.target.value })} required />
            <button type="submit" className="btn btn-primary">Add Holiday</button>
          </form>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Branch</th><th>Date</th><th>Reason</th><th></th></tr></thead>
              <tbody>
                {settings.holidays.map((h: any) => (
                  <tr key={h.id}>
                    <td className="mono">{h.branch_code}</td>
                    <td className="mono">{h.holiday_date}</td>
                    <td>{h.reason}</td>
                    <td><button className="btn btn-sm btn-danger" onClick={async () => { await apiRequest(`/api/v1/admin/holidays/${h.id}`, { method: 'DELETE' }); load(); }}>Delete</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'partners' && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Code</th><th>Name</th><th>{t('common.status')}</th><th style={{ textAlign: 'right' }}>{t('common.actions')}</th></tr></thead>
            <tbody>
              {settings.partners.map((p: any) => (
                <tr key={p.code}>
                  <td className="mono font-bold" style={{ color: 'var(--accent-brass)' }}>{p.code}</td>
                  <td className="font-bold">{p.name}</td>
                  <td><StatusBadge status={p.circuit_open ? 'CIRCUIT_OPEN' : p.status} /></td>
                  <td style={{ textAlign: 'right' }}>
                    <div className="flex gap-2 wrap" style={{ justifyContent: 'flex-end' }}>
                      <button className="btn btn-sm" onClick={async () => {
                        await apiRequest(`/api/v1/admin/partners/${p.code}/status`, { method: 'PATCH', body: JSON.stringify({ new_status: p.status === 'ACTIVE' ? 'PAUSED' : 'ACTIVE' }) });
                        load();
                      }}>
                        {p.status === 'ACTIVE' ? 'Pause Partner' : 'Activate Partner'}
                      </button>
                      <button className="btn btn-sm btn-danger" onClick={async () => {
                        await apiRequest(`/api/v1/admin/partners/${p.code}/circuit`, { method: 'PATCH', body: JSON.stringify({ circuit_open: !p.circuit_open }) });
                        load();
                      }}>
                        {p.circuit_open ? 'Close Circuit' : 'Simulate Outage'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'users' && (
        <div>
          <form
            className="panel mb-4"
            onSubmit={async (e) => {
              e.preventDefault();
              setFlash(null);
              try {
                await apiRequest('/api/v1/admin/users', {
                  method: 'POST',
                  body: JSON.stringify({
                    ...userForm,
                    user_code: userForm.user_code.trim().toUpperCase(),
                    branch_code: userForm.role === 'LIBRARIAN' ? userForm.branch_code : null,
                  }),
                });
                setFlash({ type: 'ok', text: isEn ? 'Account created.' : 'Đã tạo tài khoản.' });
                setUserForm({ user_code: '', full_name: '', email: '', password: '', role: 'STUDENT', branch_code: 'CN10' });
                load();
              } catch (err: any) {
                setFlash({ type: 'err', text: err.message });
              }
            }}
          >
            <h3 className="mb-3">{isEn ? 'Create / Link System Account' : 'Tạo / Liên kết Tài khoản Hệ thống'}</h3>
            <div className="grid-4 mb-3">
              <input className="input mono" placeholder={isEn ? 'Code (SV09/TT09)' : 'Mã (SV09/TT09)'} value={userForm.user_code} onChange={(e) => setUserForm({ ...userForm, user_code: e.target.value })} required />
              <input className="input" placeholder={isEn ? 'Full name' : 'Họ và tên'} value={userForm.full_name} onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })} required />
              <input className="input mono" type="email" placeholder="email@school.edu.vn" value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} required />
              <input className="input" type="password" placeholder={isEn ? 'Password (min 6)' : 'Mật khẩu (>=6)'} value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} minLength={6} required />
            </div>
            <div className="flex gap-2 wrap items-center">
              <select className="select" style={{ maxWidth: 180 }} value={userForm.role} onChange={(e) => setUserForm({ ...userForm, role: e.target.value })}>
                <option value="STUDENT">STUDENT</option>
                <option value="LECTURER">LECTURER</option>
                <option value="LIBRARIAN">LIBRARIAN</option>
                <option value="INVENTORY">INVENTORY</option>
                <option value="ACCOUNTANT">ACCOUNTANT</option>
                <option value="ADMIN">ADMIN</option>
              </select>
              {userForm.role === 'LIBRARIAN' && (
                <select className="select" style={{ maxWidth: 140 }} value={userForm.branch_code} onChange={(e) => setUserForm({ ...userForm, branch_code: e.target.value })}>
                  <option value="CN10">CN10</option>
                  <option value="CN03">CN03</option>
                  <option value="CNNB">CNNB</option>
                </select>
              )}
              <button type="submit" className="btn btn-primary">{isEn ? 'Create Account' : 'Tạo tài khoản'}</button>
            </div>
          </form>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Full Name</th><th>Email</th><th>Role</th><th>Branch</th></tr></thead>
              <tbody>
                {settings.users.map((u: any) => (
                  <tr key={u.id}>
                    <td className="mono font-bold">{u.user_code}</td>
                    <td>{u.full_name}</td>
                    <td className="mono text-xs">{u.email}</td>
                    <td><span className="badge badge-neutral">{u.role}</span></td>
                    <td className="mono">{u.branch_code || 'ALL'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'audit' && (
        <div>
          <div className="flex gap-2 mb-3 items-center wrap">
            <input
              className="input mono"
              style={{ maxWidth: 280 }}
              placeholder={isEn ? 'Filter by action or actor code...' : 'Lọc theo hành động hoặc mã người dùng...'}
              value={auditFilter}
              onChange={(e) => setAuditFilter(e.target.value)}
            />
          </div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th><th>After State</th></tr></thead>
              <tbody>
                {logs
                  .filter((l) => {
                    const q = auditFilter.trim().toLowerCase();
                    if (!q) return true;
                    return (
                      l.action.toLowerCase().includes(q) ||
                      l.actor_code.toLowerCase().includes(q) ||
                      l.entity_type.toLowerCase().includes(q)
                    );
                  })
                  .map((l) => (
                    <tr key={l.id}>
                      <td className="mono text-xs">{formatDateTimeLocal(l.created_at, i18n.language)}</td>
                      <td className="mono font-bold">{l.actor_code}</td>
                      <td className="mono text-xs" style={{ color: 'var(--accent-brass)', fontWeight: 600 }}>{l.action}</td>
                      <td className="mono text-xs">{l.entity_type}#{l.entity_id}</td>
                      <td className="mono text-xs" style={{ maxWidth: 320, overflowWrap: 'anywhere' }}>{l.after_state || l.note || '—'}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
