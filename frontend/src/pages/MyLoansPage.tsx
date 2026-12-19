import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { CalendarPlus, QrCode, RefreshCw, X } from 'lucide-react';
import { apiRequest, downloadDueDateICS, formatDateLocal, formatDateTimeLocal, formatMoney } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

export const MyLoansPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const { user } = useAuth();
  const [data, setData] = useState<any>(null);
  const [countdown, setCountdown] = useState(60);
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = useCallback(async () => {
    const res = await apiRequest('/api/v1/reader/overview');
    setData(res);
    if (res?.qr_card?.expires_in_seconds != null) {
      setCountdown(res.qr_card.expires_in_seconds);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    const timer = setInterval(() => {
      setCountdown((prev) => {
        if (prev <= 1) {
          apiRequest('/api/v1/auth/qr-card')
            .then((qr) => {
              setData((d: any) => (d ? { ...d, qr_card: qr } : d));
              setCountdown(qr.expires_in_seconds);
            })
            .catch(() => {});
          return 60;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const act = async (path: string) => {
    setFlash(null);
    try {
      await apiRequest(path, { method: 'POST' });
      setFlash({ type: 'ok', text: 'OK' });
      await load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  if (!data) return <div className="text-muted">{t('common.loading')}</div>;

  const activeLoans = data.loans.filter((l: any) => l.status === 'ON_LOAN').length;
  const activeHolds = data.reservations.filter((r: any) => ['PENDING', 'PENDING_TRANSFER', 'READY_FOR_PICKUP'].includes(r.status)).length;
  const unpaidTotal = data.fines.filter((f: any) => !f.paid).reduce((s: number, f: any) => s + f.amount_vnd, 0);

  return (
    <div>
      <div className="page-header" style={{ marginBottom: 0, borderBottom: 'none', paddingBottom: 16 }}>
        <div>
          <div className="page-eyebrow">{t('myLoans.eyebrow')}</div>
          <h1>{t('myLoans.title')}</h1>
          <p className="page-desc">{t('myLoans.subtitle')}</p>
        </div>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm btn-quiet" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      {/* Ruled KPI Strip + Dynamic QR Token */}
      <div className="kpi-strip mb-6">
        <div className="kpi-cell">
          <div className="kpi-label">{t('myLoans.activeLoans')}</div>
          <div className="kpi-value">{activeLoans}</div>
          <div className="kpi-sub">Total history: {data.loans.length}</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">{t('myLoans.reservations')}</div>
          <div className="kpi-value">{activeHolds}</div>
          <div className="kpi-sub">Active queue entries</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">{t('myLoans.fines')}</div>
          <div className="kpi-value" style={{ fontSize: '1.5rem' }}>
            {formatMoney(unpaidTotal, i18n.language)}
          </div>
          <div className="kpi-sub">{data.fines.length} record(s)</div>
        </div>
        <div className="kpi-cell" style={{ gridColumn: 'span 2' }}>
          <div className="flex justify-between items-center">
            <span className="kpi-label flex items-center gap-2"><QrCode size={13} /> {t('myLoans.qrTitle')}</span>
            <span className="mono text-xs" style={{ color: 'var(--accent-brass)' }}>
              {t('myLoans.qrRefresh')} {countdown}s
            </span>
          </div>
          <div className="mono font-bold mt-2" style={{ fontSize: '0.88rem', wordBreak: 'break-all', color: 'var(--brand-oxford)' }}>
            {data.qr_card?.token}
          </div>
          <div className="kpi-sub">{user?.user_code} · {user?.full_name} ({user?.role})</div>
        </div>
      </div>

      <h2 className="mb-3">{t('myLoans.activeLoans')}</h2>
      <div className="table-wrap mb-6">
        <table>
          <thead>
            <tr><th>Book</th><th>Barcode</th><th>{t('common.branch')}</th><th>Due Date</th><th>{t('common.status')}</th><th>{t('common.actions')}</th></tr>
          </thead>
          <tbody>
            {data.loans.length === 0 ? (
              <tr><td colSpan={6} className="text-muted">{t('common.empty')}</td></tr>
            ) : data.loans.map((ln: any) => (
              <tr key={ln.id}>
                <td>
                  <div className="font-serif font-bold">{ln.book_title}</div>
                  <div className="text-xs text-muted">{ln.book_author}</div>
                </td>
                <td className="mono">{ln.barcode}</td>
                <td className="mono">{ln.borrow_branch_code}</td>
                <td className="mono">
                  {formatDateLocal(ln.due_date, i18n.language)}
                  {ln.is_overdue && <span className="status-dot st-danger" style={{ marginLeft: 8 }}>OVERDUE</span>}
                </td>
                <td><StatusBadge status={ln.status} /></td>
                <td>
                  <div className="flex gap-2 wrap items-center">
                    {ln.status === 'ON_LOAN' && (
                      <button className="btn btn-sm" onClick={() => downloadDueDateICS(ln.book_title, ln.barcode, ln.due_date)}>
                        <CalendarPlus size={13} /> {t('myLoans.addCalendar')}
                      </button>
                    )}
                    {user?.role === 'STUDENT' ? (
                      <span className="text-xs text-muted">{t('myLoans.studentNoRenew')}</span>
                    ) : ln.can_renew ? (
                      <button className="btn btn-sm btn-primary" onClick={() => act(`/api/v1/loans/${ln.id}/renew`)}>
                        <RefreshCw size={13} /> {t('myLoans.renew')}
                      </button>
                    ) : null}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid-2">
        <div>
          <h2 className="mb-3">{t('myLoans.reservations')}</h2>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Book</th><th>Branch</th><th>Expires</th><th>{t('common.status')}</th><th></th></tr></thead>
              <tbody>
                {data.reservations.length === 0 ? (
                  <tr><td colSpan={5} className="text-muted">{t('common.empty')}</td></tr>
                ) : data.reservations.map((r: any) => (
                  <tr key={r.id}>
                    <td>{r.book_title}</td>
                    <td className="mono">{r.pickup_branch_code}</td>
                    <td className="mono text-xs">{formatDateTimeLocal(r.expires_at, i18n.language)}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td>
                      {['PENDING', 'PENDING_TRANSFER', 'READY_FOR_PICKUP'].includes(r.status) && (
                        <button className="btn btn-sm btn-danger" onClick={() => act(`/api/v1/reservations/${r.id}/cancel`)}>
                          {t('myLoans.cancelHold')}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div>
          <h2 className="mb-3">{t('myLoans.fines')}</h2>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Book</th><th>Late Days</th><th>Amount</th><th>Points</th><th>{t('common.status')}</th></tr></thead>
              <tbody>
                {data.fines.length === 0 ? (
                  <tr><td colSpan={5} className="text-muted">{t('common.empty')}</td></tr>
                ) : data.fines.map((f: any) => (
                  <tr key={f.id}>
                    <td>{f.book_title} <span className="mono text-xs text-muted">({f.barcode})</span></td>
                    <td className="mono">{f.late_days}</td>
                    <td className="mono font-bold">{formatMoney(f.amount_vnd, i18n.language)}</td>
                    <td className="mono text-xs">-{f.deducted_points} {f.point_type}</td>
                    <td><StatusBadge status={f.paid ? 'OK' : 'LOST'} label={f.paid ? t('myLoans.paid') : t('myLoans.unpaid')} /></td>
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
