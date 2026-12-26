import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { CheckCircle2, Clock, Search, X } from 'lucide-react';
import { apiRequest, formatDateLocal, formatDateTimeLocal, formatMoney } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

export const DeskPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { user } = useAuth();
  const isAdmin = user?.role === 'ADMIN';
  const [branchOverride, setBranchOverride] = useState('CN10');
  const [data, setData] = useState<any>(null);

  // Checkout 2-step state
  const [borrowerCode, setBorrowerCode] = useState('');
  const [checkoutBarcode, setCheckoutBarcode] = useState('');
  const [checkoutPreview, setCheckoutPreview] = useState<any>(null);
  const [checkoutSubmitting, setCheckoutSubmitting] = useState(false);

  // Return 2-step state
  const [returnBarcode, setReturnBarcode] = useState('');
  const [returnDate, setReturnDate] = useState('');
  const [returnCondition, setReturnCondition] = useState<'GOOD' | 'DAMAGED'>('GOOD');
  const [returnNote, setReturnNote] = useState('');
  const [returnPreview, setReturnPreview] = useState<any>(null);
  const [returnSubmitting, setReturnSubmitting] = useState(false);

  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = useCallback(async () => {
    const qs = isAdmin ? `?branch=${encodeURIComponent(branchOverride)}` : '';
    const res = await apiRequest(`/api/v1/desk/overview${qs}`);
    setData(res);
  }, [isAdmin, branchOverride]);

  useEffect(() => {
    load();
  }, [load]);

  const verifyCheckout = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    setCheckoutPreview(null);
    try {
      const qs = new URLSearchParams({
        borrower_code: borrowerCode.trim().toUpperCase(),
        barcode: checkoutBarcode.trim().toUpperCase(),
      });
      const prev = await apiRequest(`/api/v1/desk/checkout/preview?${qs.toString()}`);
      setCheckoutPreview(prev);
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const confirmCheckout = async () => {
    if (!checkoutPreview || checkoutSubmitting) return;
    setFlash(null);
    setCheckoutSubmitting(true);
    try {
      const res = await apiRequest('/api/v1/desk/checkout', {
        method: 'POST',
        body: JSON.stringify({
          borrower_code: checkoutPreview.borrower_code,
          barcode: checkoutPreview.barcode,
          idempotency_key: `desk-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        }),
      });
      setFlash({
        type: 'ok',
        text: `Checkout OK: ${res.barcode} → ${res.borrower_code} (${isEn ? 'Due' : 'Hạn'}: ${formatDateLocal(res.due_date, i18n.language)})`,
      });
      setBorrowerCode('');
      setCheckoutBarcode('');
      setCheckoutPreview(null);
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    } finally {
      setCheckoutSubmitting(false);
    }
  };

  const verifyReturn = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    setReturnPreview(null);
    try {
      const cleanCode = encodeURIComponent(returnBarcode.trim().toUpperCase());
      const qs = returnDate ? `?return_date=${encodeURIComponent(returnDate)}` : '';
      const prev = await apiRequest(`/api/v1/desk/return/preview/${cleanCode}${qs}`);
      setReturnPreview(prev);
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const confirmReturn = async () => {
    if (!returnPreview || returnSubmitting) return;
    if ((returnCondition === 'DAMAGED' || returnPreview.requires_offline_note) && !returnNote.trim()) {
      setFlash({
        type: 'err',
        text: isEn
          ? 'Please enter a condition/slip note before confirming return.'
          : 'Vui lòng nhập ghi chú tình trạng / số biên bản trước khi xác nhận trả.',
      });
      return;
    }
    setFlash(null);
    setReturnSubmitting(true);
    try {
      const res = await apiRequest('/api/v1/desk/return', {
        method: 'POST',
        body: JSON.stringify({
          barcode: returnPreview.barcode,
          return_date: returnDate || null,
          return_note: returnNote || null,
          condition: returnCondition,
        }),
      });
      setFlash({
        type: 'ok',
        text: `Returned ${res.barcode} (${res.copy_status} · ${res.condition})${res.late_days > 0 ? ` · Late ${res.late_days}d · ${formatMoney(res.fine_vnd, i18n.language)}` : ''}`,
      });
      setReturnBarcode('');
      setReturnDate('');
      setReturnNote('');
      setReturnCondition('GOOD');
      setReturnPreview(null);
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    } finally {
      setReturnSubmitting(false);
    }
  };

  const act = async (path: string, body?: any) => {
    setFlash(null);
    try {
      const res = await apiRequest(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
      setFlash({ type: 'ok', text: res?.status ? `OK (${res.status})` : 'OK' });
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
        <div className="flex gap-2 items-center wrap">
          {isAdmin && (
            <select
              className="select"
              style={{ maxWidth: 140 }}
              value={branchOverride}
              onChange={(e) => setBranchOverride(e.target.value)}
            >
              <option value="CN10">CN10</option>
              <option value="CN03">CN03</option>
              <option value="CNNB">CNNB</option>
            </select>
          )}
          <button className="btn btn-brass" onClick={() => act('/api/v1/reservations/expire')}>
            <Clock size={15} /> {t('desk.expireHolds')}
          </button>
        </div>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      <div className="grid-2 mb-4">
        {/* 2-Step Checkout */}
        <form className="panel" onSubmit={verifyCheckout}>
          <h2 className="mb-3">{t('desk.checkoutTitle')}</h2>
          <div className="mb-3">
            <label className="label">{t('desk.borrowerCode')}</label>
            <input
              className="input mono"
              value={borrowerCode}
              placeholder={isEn ? 'e.g., SV01' : 'VD: SV01'}
              onChange={(e) => {
                setBorrowerCode(e.target.value);
                setCheckoutPreview(null);
              }}
              required
            />
          </div>
          <div className="mb-3">
            <label className="label">{t('desk.barcode')}</label>
            <input
              className="input mono"
              value={checkoutBarcode}
              placeholder={`${data.branch_code}-0001`}
              onChange={(e) => {
                setCheckoutBarcode(e.target.value);
                setCheckoutPreview(null);
              }}
              required
            />
          </div>

          {!checkoutPreview ? (
            <button type="submit" className="btn btn-brass">
              <Search size={14} /> {isEn ? 'Step 1: Verify Borrower & Copy' : 'Bước 1: Kiểm tra thông tin'}
            </button>
          ) : (
            <div className="alert alert-info mb-2" style={{ flexDirection: 'column', alignItems: 'stretch', gap: 8 }}>
              <div className="text-xs">
                <div><strong>{checkoutPreview.borrower_code}</strong> — {checkoutPreview.borrower_name} ({checkoutPreview.borrower_role})</div>
                <div>{isEn ? 'Active loans' : 'Đang mượn'}: <span className="mono">{checkoutPreview.active_loans} / {checkoutPreview.max_loans}</span></div>
                <div>{isEn ? 'Book' : 'Sách'}: <strong>{checkoutPreview.book_title}</strong> (<span className="mono">{checkoutPreview.barcode}</span> · {checkoutPreview.copy_status})</div>
                <div>{isEn ? 'Due date' : 'Hạn trả dự kiến'}: <span className="mono">{formatDateLocal(checkoutPreview.due_date, i18n.language)}</span></div>
              </div>
              <div className="flex gap-2">
                <button type="button" className="btn btn-primary" disabled={checkoutSubmitting} onClick={confirmCheckout}>
                  <CheckCircle2 size={14} /> {checkoutSubmitting ? t('common.loading') : (isEn ? 'Step 2: Confirm Checkout' : 'Bước 2: Xác nhận cho mượn')}
                </button>
                <button type="button" className="btn" onClick={() => setCheckoutPreview(null)}>{t('common.cancel')}</button>
              </div>
            </div>
          )}
        </form>

        {/* 2-Step Return with Condition & Fine Preview */}
        <form className="panel" onSubmit={verifyReturn}>
          <h2 className="mb-3">{t('desk.returnTitle')}</h2>
          <div className="mb-3">
            <label className="label">{t('desk.barcode')}</label>
            <input
              className="input mono"
              value={returnBarcode}
              placeholder={`${data.branch_code}-0001`}
              onChange={(e) => {
                setReturnBarcode(e.target.value);
                setReturnPreview(null);
              }}
              required
            />
          </div>
          <div className="grid-2 mb-3">
            <div>
              <label className="label">{t('desk.returnDate')}</label>
              <input
                className="input"
                type="date"
                value={returnDate}
                onChange={(e) => {
                  setReturnDate(e.target.value);
                  setReturnPreview(null);
                }}
              />
            </div>
            <div>
              <label className="label">{isEn ? 'Book condition' : 'Tình trạng sách'}</label>
              <select
                className="select"
                value={returnCondition}
                onChange={(e) => setReturnCondition(e.target.value as 'GOOD' | 'DAMAGED')}
              >
                <option value="GOOD">{isEn ? 'GOOD (Intact)' : 'GOOD (Nguyên vẹn)'}</option>
                <option value="DAMAGED">{isEn ? 'DAMAGED (Note required)' : 'DAMAGED (Hư hại - cần ghi chú)'}</option>
              </select>
            </div>
          </div>
          <div className="mb-3">
            <label className="label">{t('desk.returnNote')}</label>
            <input
              className="input"
              value={returnNote}
              onChange={(e) => setReturnNote(e.target.value)}
              placeholder={returnCondition === 'DAMAGED' ? (isEn ? 'Describe damage...' : 'Mô tả hư hại...') : 'BB-2026-...'}
            />
          </div>

          {!returnPreview ? (
            <button type="submit" className="btn btn-brass">
              <Search size={14} /> {isEn ? 'Step 1: Verify Return & Fine' : 'Bước 1: Kiểm tra sách trả'}
            </button>
          ) : (
            <div className={`alert ${returnPreview.late_days > 0 ? 'alert-err' : 'alert-info'} mb-2`} style={{ flexDirection: 'column', alignItems: 'stretch', gap: 8 }}>
              <div className="text-xs">
                <div><strong>{returnPreview.book_title}</strong> (<span className="mono">{returnPreview.barcode}</span>)</div>
                <div>{isEn ? 'Borrower' : 'Bạn đọc'}: <strong>{returnPreview.borrower_code}</strong> — {returnPreview.borrower_name}</div>
                <div>{isEn ? 'Due' : 'Hạn trả'}: <span className="mono">{formatDateLocal(returnPreview.due_date, i18n.language)}</span></div>
                {returnPreview.is_cross_branch && (
                  <div>{isEn ? 'Cross-branch return → Home branch:' : 'Trả khác chi nhánh → CN gốc:'} <span className="mono">{returnPreview.home_branch_code}</span></div>
                )}
                {returnPreview.late_days > 0 && (
                  <div>
                    <strong>{isEn ? 'Overdue' : 'Trễ hạn'}: {returnPreview.late_days}d · {formatMoney(returnPreview.fine_vnd, i18n.language)} · -{returnPreview.deducted_points} ({returnPreview.point_type})</strong>
                  </div>
                )}
              </div>
              <div className="flex gap-2">
                <button type="button" className="btn btn-primary" disabled={returnSubmitting} onClick={confirmReturn}>
                  <CheckCircle2 size={14} /> {returnSubmitting ? t('common.loading') : (isEn ? 'Step 2: Confirm Return' : 'Bước 2: Xác nhận trả sách')}
                </button>
                <button type="button" className="btn" onClick={() => setReturnPreview(null)}>{t('common.cancel')}</button>
              </div>
            </div>
          )}
        </form>
      </div>

      <div className="grid-2 mb-4">
        <div>
          <h3 className="mb-2">{t('desk.readyHolds')}</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>User</th><th>Book</th><th>Barcode</th><th>{t('common.actions')}</th></tr></thead>
              <tbody>
                {data.ready_holds.length === 0 ? <tr><td colSpan={4} className="text-muted">{t('common.empty')}</td></tr> : data.ready_holds.map((r: any) => (
                  <tr key={r.id}>
                    <td className="mono">{r.user_code}</td>
                    <td>
                      <div className="font-bold">{r.book_title}</div>
                      <div className="mono text-xs text-muted">{formatDateTimeLocal(r.expires_at, i18n.language)}</div>
                    </td>
                    <td className="mono">{r.copy_barcode}</td>
                    <td>
                      <div className="flex gap-2 wrap">
                        <button
                          className="btn btn-sm btn-primary"
                          onClick={() => {
                            setBorrowerCode(r.user_code);
                            setCheckoutBarcode(r.copy_barcode || '');
                            setCheckoutPreview(null);
                          }}
                        >
                          {isEn ? 'Confirm' : 'Xác nhận'}
                        </button>
                        <button
                          className="btn btn-sm btn-danger"
                          onClick={() => act(`/api/v1/reservations/${r.id}/cancel`)}
                        >
                          {isEn ? 'Decline' : 'Từ chối'}
                        </button>
                      </div>
                    </td>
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
                      <div className="flex gap-2 wrap">
                        {p.local_available_copies.length > 0 && (
                          <button className="btn btn-sm btn-primary" onClick={() => act('/api/v1/transfers', { reservation_id: p.id, copy_id: p.local_available_copies[0].id })}>
                            {t('desk.dispatch')} {p.local_available_copies[0].barcode}
                          </button>
                        )}
                        <button className="btn btn-sm btn-danger" onClick={() => act(`/api/v1/reservations/${p.id}/cancel`)}>
                          {isEn ? 'Decline' : 'Từ chối'}
                        </button>
                      </div>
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
                    <td className="flex gap-2">
                      {tr.to_branch_code === data.branch_code && (
                        <button className="btn btn-sm btn-primary" onClick={() => act(`/api/v1/transfers/${tr.id}/receive`)}>
                          {t('desk.receive')}
                        </button>
                      )}
                      {tr.from_branch_code === data.branch_code && tr.reason === 'CROSS_BRANCH_RETURN' && (
                        <button className="btn btn-sm" onClick={() => act(`/api/v1/transfers/${tr.id}/keep`)}>
                          {t('desk.keep')}
                        </button>
                      )}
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
