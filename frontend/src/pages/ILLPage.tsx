import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

const NEXT_STEPS: Record<string, string[]> = {
  SUBMITTED: ['APPROVED', 'REJECTED'],
  APPROVED: ['IN_TRANSIT', 'REJECTED'],
  IN_TRANSIT: ['RECEIVED_AT_BRANCH'],
  RECEIVED_AT_BRANCH: ['LOANED'],
  LOANED: ['RETURNED'],
  RETURNED: ['SENT_BACK'],
};

export const ILLPage: React.FC = () => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [form, setForm] = useState({ partner_code: 'ABC', branch_code: 'CN10', book_title: '', book_author: '', isbn: '' });
  const [rejectReason, setRejectReason] = useState('');
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = useCallback(async () => {
    setItems(await apiRequest('/api/v1/ill'));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    try {
      await apiRequest('/api/v1/ill', { method: 'POST', body: JSON.stringify(form) });
      setFlash({ type: 'ok', text: 'Submitted ILL request' });
      setForm({ ...form, book_title: '', book_author: '', isbn: '' });
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const transition = async (id: number, newStatus: string) => {
    setFlash(null);
    try {
      await apiRequest(`/api/v1/ill/${id}/transition`, {
        method: 'POST',
        body: JSON.stringify({ new_status: newStatus, reject_reason: newStatus === 'REJECTED' ? rejectReason : '' }),
      });
      setFlash({ type: 'ok', text: `→ ${newStatus}` });
      setRejectReason('');
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">CR-1 · Inter-Library Loan (ĐH ABC)</div>
          <h1>{t('nav.ill')}</h1>
        </div>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      {user && ['STUDENT', 'LECTURER'].includes(user.role) && (
        <form className="panel mb-4" onSubmit={submit}>
          <h3 className="mb-3">New ILL Request (ĐH ABC)</h3>
          <div className="grid-4 mb-3">
            <select className="select" value={form.branch_code} onChange={(e) => setForm({ ...form, branch_code: e.target.value })}>
              <option value="CN10">CN10</option><option value="CN03">CN03</option><option value="CNNB">CNNB</option>
            </select>
            <input className="input" placeholder="Book title" value={form.book_title} onChange={(e) => setForm({ ...form, book_title: e.target.value })} required />
            <input className="input" placeholder="Author" value={form.book_author} onChange={(e) => setForm({ ...form, book_author: e.target.value })} required />
            <input className="input mono" placeholder="ISBN (optional)" value={form.isbn} onChange={(e) => setForm({ ...form, isbn: e.target.value })} />
          </div>
          <button type="submit" className="btn btn-primary">Submit Request</button>
        </form>
      )}

      {user && ['LIBRARIAN', 'ADMIN'].includes(user.role) && (
        <div className="panel-subtle mb-3 flex gap-2 items-center wrap">
          <span className="text-xs font-bold">Rejection reason (when clicking REJECTED):</span>
          <input className="input" style={{ maxWidth: 320 }} value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} placeholder="Partner out of stock..." />
        </div>
      )}

      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>User</th><th>Branch</th><th>Book</th><th>{t('common.status')}</th><th>{t('common.actions')}</th></tr></thead>
          <tbody>
            {items.length === 0 ? <tr><td colSpan={6} className="text-muted">{t('common.empty')}</td></tr> : items.map((r) => (
              <tr key={r.id}>
                <td className="mono">#{r.id}</td>
                <td className="mono">{r.user_code}</td>
                <td className="mono">{r.branch_code}</td>
                <td>
                  <div className="font-bold">{r.book_title}</div>
                  <div className="text-xs text-muted">{r.book_author} {r.reject_reason ? `· Reason: ${r.reject_reason}` : ''}</div>
                </td>
                <td><StatusBadge status={r.status} /></td>
                <td>
                  {user && ['LIBRARIAN', 'ADMIN'].includes(user.role) && (
                    <div className="flex gap-2 wrap">
                      {(NEXT_STEPS[r.status] || []).map((st) => (
                        <button key={st} className={`btn btn-sm ${st === 'REJECTED' ? 'btn-danger' : 'btn-primary'}`} onClick={() => transition(r.id, st)}>
                          {st}
                        </button>
                      ))}
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
