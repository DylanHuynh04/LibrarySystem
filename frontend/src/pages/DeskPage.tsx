import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Clock, X } from 'lucide-react';
import { apiRequest, formatDateLocal, formatDateTimeLocal, formatMoney } from '../lib/api';
import { StatusBadge } from '../components/StatusBadge';

export const DeskPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const [data, setData] = useState<any>(null);
  const [borrowerCode, setBorrowerCode] = useState('SV02');
  const [checkoutBarcode, setCheckoutBarcode] = useState('CN10-0002');
  const [returnBarcode, setReturnBarcode] = useState('');
  const [returnDate, setReturnDate] = useState('');
  const [returnNote, setReturnNote] = useState('');
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = useCallback(async () => {
    const res = await apiRequest('/api/v1/desk/overview');
    setData(res);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const checkout = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    try {
      const res = await apiRequest('/api/v1/desk/checkout', {
        method: 'POST',
        body: JSON.stringify({
          borrower_code: borrowerCode,
          barcode: checkoutBarcode,
          idempotency_key: `desk-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        }),
      });
      setFlash({ type: 'ok', text: `Checkout OK: ${res.barcode} → ${res.borrower_code} (Due: ${formatDateLocal(res.due_date, i18n.language)})` });
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const handleReturn = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    try {
      const res = await apiRequest('/api/v1/desk/return', {
        method: 'POST',
        body: JSON.stringify({
          barcode: returnBarcode,
          return_date: returnDate || null,
          return_note: returnNote || null,
        }),
      });
      setFlash({
        type: 'ok',
        text: `Returned ${res.barcode} (${res.copy_status})${res.late_days > 0 ? ` · Late ${res.late_days}d · ${formatMoney(res.fine_vnd, i18n.language)}` : ''}`,
      });
      setReturnBarcode('');
      setReturnDate('');
      setReturnNote('');
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const act = async (path: string, body?: any) => {
    setFlash(null);
    try {
      const res = await apiRequest(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
      setFlash({ type: 'ok', text: JSON.stringify(res) });
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  if (!data) return <div className="text-muted">{t('common.loading')}</div>;

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">{t('desk.eyebrow')} · {data.branch_code}</div>
          <h1>{t('desk.title')} ({data.branch_code})</h1>
        </div>
        <button className="btn btn-brass" onClick={() => act('/api/v1/reservations/expire')}>
          <Clock size={15} /> {t('desk.expireHolds')}
        </button>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      <div className="grid-2 mb-4">
        <form className="panel" onSubmit={checkout}>
          <h2 className="mb-3">{t('desk.checkoutTitle')}</h2>
          <div className="mb-3">
            <label className="label">{t('desk.borrowerCode')}</label>
            <input className="input mono" value={borrowerCode} onChange={(e) => setBorrowerCode(e.target.value)} required />
          </div>
          <div className="mb-3">
            <label className="label">{t('desk.barcode')}</label>
            <input className="input mono" value={checkoutBarcode} onChange={(e) => setCheckoutBarcode(e.target.value)} required />
          </div>
          <button type="submit" className="btn btn-primary">{t('desk.checkoutTitle')}</button>
        </form>

        <form className="panel" onSubmit={handleReturn}>
          <h2 className="mb-3">{t('desk.returnTitle')}</h2>
          <div className="mb-3">
            <label className="label">{t('desk.barcode')}</label>
            <input className="input mono" value={returnBarcode} onChange={(e) => setReturnBarcode(e.target.value)} required />
          </div>
          <div className="grid-2 mb-3">
            <div>
              <label className="label">{t('desk.returnDate')}</label>
              <input className="input" type="date" value={returnDate} onChange={(e) => setReturnDate(e.target.value)} />
            </div>
            <div>
              <label className="label">{t('desk.returnNote')}</label>
              <input className="input" value={returnNote} onChange={(e) => setReturnNote(e.target.value)} placeholder="BB-2026-..." />
            </div>
          </div>
          <button type="submit" className="btn btn-primary">{t('desk.returnTitle')}</button>
        </form>
      </div>

      <div className="grid-2 mb-4">
        <div>
          <h3 className="mb-2">{t('desk.readyHolds')}</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>User</th><th>Book</th><th>Barcode</th><th>Expires</th></tr></thead>
              <tbody>
                {data.ready_holds.length === 0 ? <tr><td colSpan={4} className="text-muted">{t('common.empty')}</td></tr> : data.ready_holds.map((r: any) => (
                  <tr key={r.id}>
                    <td className="mono">{r.user_code}</td>
                    <td>{r.book_title}</td>
                    <td className="mono">{r.copy_barcode}</td>
                    <td className="mono text-xs">{formatDateTimeLocal(r.expires_at, i18n.language)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div>
          <h3 className="mb-2">{t('desk.unpaidFines')}</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>User</th><th>Barcode</th><th>Amount</th><th></th></tr></thead>
              <tbody>
                {data.unpaid_fines.length === 0 ? <tr><td colSpan={4} className="text-muted">{t('common.empty')}</td></tr> : data.unpaid_fines.map((f: any) => (
                  <tr key={f.id}>
                    <td className="mono">{f.user_code}</td>
                    <td className="mono">{f.barcode}</td>
                    <td className="mono font-bold">{formatMoney(f.amount_vnd, i18n.language)}</td>
                    <td><button className="btn btn-sm btn-primary" onClick={() => act(`/api/v1/fines/${f.id}/pay`)}>{t('desk.pay')}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div>
          <h3 className="mb-2">{t('desk.pendingTransfers')}</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>User</th><th>Book</th><th>Pickup</th><th>{t('common.actions')}</th></tr></thead>
              <tbody>
                {data.pending_transfers.length === 0 ? <tr><td colSpan={4} className="text-muted">{t('common.empty')}</td></tr> : data.pending_transfers.map((p: any) => (
                  <tr key={p.id}>
                    <td className="mono">{p.user_code}</td>
                    <td>{p.book_title}</td>
                    <td className="mono">{p.pickup_branch_code}</td>
                    <td>
                      {p.local_available_copies.length > 0 ? (
                        <button className="btn btn-sm btn-primary" onClick={() => act('/api/v1/transfers', { reservation_id: p.id, copy_id: p.local_available_copies[0].id })}>
                          {t('desk.dispatch')} {p.local_available_copies[0].barcode}
                        </button>
                      ) : <span className="text-xs text-muted">—</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div>
          <h3 className="mb-2">{t('desk.inTransit')}</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Barcode</th><th>Route</th><th>Reason</th><th>{t('common.actions')}</th></tr></thead>
              <tbody>
                {data.transfers.length === 0 ? <tr><td colSpan={4} className="text-muted">{t('common.empty')}</td></tr> : data.transfers.map((tr: any) => (
                  <tr key={tr.id}>
                    <td className="mono">{tr.barcode}</td>
                    <td className="mono">{tr.from_branch_code} → {tr.to_branch_code}</td>
                    <td><StatusBadge status={tr.reason} /></td>
                    <td>
                      <div className="flex gap-2">
                        {tr.to_branch_code === data.branch_code && (
                          <button className="btn btn-sm btn-primary" onClick={() => act(`/api/v1/transfers/${tr.id}/receive`)}>{t('desk.receive')}</button>
                        )}
                        {tr.reason === 'CROSS_BRANCH_RETURN' && (
                          <button className="btn btn-sm btn-brass" onClick={() => act(`/api/v1/transfers/${tr.id}/keep`)}>{t('desk.keep')}</button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
