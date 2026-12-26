import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ArrowRight, BookOpen, Building2, Search, X } from 'lucide-react';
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
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { user } = useAuth();

  const [items, setItems] = useState<any[]>([]);
  const [partnerCatalog, setPartnerCatalog] = useState<any>({ items: [], categories: [], partners: [] });
  const [partnerOrders, setPartnerOrders] = useState<any[]>([]);
  const [tab, setTab] = useState<'catalog' | 'requests' | 'orders'>('catalog');

  const [q, setQ] = useState('');
  const [partnerFilter, setPartnerFilter] = useState('');
  const [catFilter, setCatFilter] = useState('');
  const [pickupBranch, setPickupBranch] = useState('CN10');

  const [form, setForm] = useState({ partner_code: 'ABC', branch_code: 'CN10', book_title: '', book_author: '', isbn: '' });
  const [rejectReason, setRejectReason] = useState('');
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const isReader = user && ['STUDENT', 'LECTURER'].includes(user.role);
  const isStaff = user && ['LIBRARIAN', 'ADMIN', 'INVENTORY'].includes(user.role);
  const canTransition = user && ['LIBRARIAN', 'ADMIN'].includes(user.role);

  const load = useCallback(async () => {
    const params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    if (partnerFilter) params.set('partner_code', partnerFilter);
    if (catFilter) params.set('category', catFilter);

    const [illList, catData] = await Promise.all([
      apiRequest('/api/v1/ill'),
      apiRequest(`/api/v1/ill/partner-catalog?${params.toString()}`),
    ]);
    setItems(illList);
    setPartnerCatalog(catData);

    if (isStaff) {
      apiRequest('/api/v1/ill/partner-orders').then(setPartnerOrders).catch(() => {});
    }
  }, [q, partnerFilter, catFilter, isStaff]);

  useEffect(() => {
    load();
  }, [load]);

  const requestFromCatalog = async (book: any) => {
    setFlash(null);
    try {
      const res = await apiRequest('/api/v1/ill', {
        method: 'POST',
        body: JSON.stringify({
          partner_code: book.partner_code,
          branch_code: pickupBranch,
          book_title: book.title,
          book_author: book.author,
          isbn: book.isbn,
        }),
      });
      setFlash({
        type: 'ok',
        text: isEn
          ? `ILL #${res.id} submitted to ${res.partner_code} (stock reserved: ${res.stock_reserved ? 'Yes' : 'Queued'}).`
          : `Đã gửi yêu cầu ILL #${res.id} tới ${res.partner_code} (giữ bản: ${res.stock_reserved ? 'Đã giữ' : 'Chờ xử lý'}).`,
      });
      setTab('requests');
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    try {
      const res = await apiRequest('/api/v1/ill', { method: 'POST', body: JSON.stringify(form) });
      setFlash({ type: 'ok', text: `Submitted ILL #${res.id} (${res.partner_code})` });
      setForm({ ...form, book_title: '', book_author: '', isbn: '' });
      setTab('requests');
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
      setFlash({ type: 'ok', text: `ILL #${id} → ${newStatus}` });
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
          <div className="page-eyebrow">CR-1 · Inter-Library Loan · ĐH ABC & KTH</div>
          <h1>{t('nav.ill')}</h1>
          <p className="page-desc">
            {isEn
              ? 'Browse the federated catalog hosted on the simulated external partner database and track inter-library loan orders end-to-end.'
              : 'Tra cứu kho sách liên kết trên cơ sở dữ liệu đối tác giả lập (ĐH ABC & KTH) và theo dõi toàn bộ vòng đời mượn liên thư viện.'}
          </p>
        </div>
        <div className="flex gap-2 wrap">
          {(partnerCatalog.partners || []).map((p: any) => (
            <span key={p.code} className="mono text-xs" style={{ padding: '4px 10px', border: '1px solid var(--border-hairline)', background: 'var(--bg-surface)' }}>
              <strong>{p.code}</strong> · {p.circuit_open ? 'CIRCUIT_OPEN' : p.status}
            </span>
          ))}
        </div>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      <div className="tabs">
        <button className={`tab-btn ${tab === 'catalog' ? 'active' : ''}`} onClick={() => setTab('catalog')}>
          <BookOpen size={14} style={{ display: 'inline', verticalAlign: 'text-bottom', marginRight: 6 }} />
          {isEn ? `Partner Catalog (${partnerCatalog.total || 0})` : `Kho sách đối tác (${partnerCatalog.total || 0})`}
        </button>
        <button className={`tab-btn ${tab === 'requests' ? 'active' : ''}`} onClick={() => setTab('requests')}>
          <Building2 size={14} style={{ display: 'inline', verticalAlign: 'text-bottom', marginRight: 6 }} />
          {isEn ? `ILL Requests (${items.length})` : `Yêu cầu mượn (${items.length})`}
        </button>
        {isStaff && (
          <button className={`tab-btn ${tab === 'orders' ? 'active' : ''}`} onClick={() => setTab('orders')}>
            {isEn ? `Partner DB Orders (${partnerOrders.length})` : `Đơn hàng DB đối tác (${partnerOrders.length})`}
          </button>
        )}
      </div>

      {tab === 'catalog' && (
        <div>
          <form
            className="opac-search-bar mb-4"
            onSubmit={(e) => {
              e.preventDefault();
              load();
            }}
          >
            <div>
              <label className="label">{t('common.search')}</label>
              <input
                className="input"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder={isEn ? 'Title, author, ISBN, or topic...' : 'Tên sách, tác giả, ISBN, chủ đề...'}
              />
            </div>
            <div>
              <label className="label">{isEn ? 'Partner' : 'Đối tác'}</label>
              <select className="select" value={partnerFilter} onChange={(e) => setPartnerFilter(e.target.value)}>
                <option value="">{t('common.all')}</option>
                {(partnerCatalog.partners || []).map((p: any) => (
                  <option key={p.code} value={p.code}>{p.code} — {p.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label">{isEn ? 'Category' : 'Thể loại'}</label>
              <select className="select" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
                <option value="">{t('common.all')}</option>
                {(partnerCatalog.categories || []).map((c: string) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div className="flex gap-2" style={{ alignItems: 'flex-end' }}>
              {isReader && (
                <div style={{ minWidth: 110 }}>
                  <label className="label">{isEn ? 'Pickup' : 'Nhận tại'}</label>
                  <select className="select" value={pickupBranch} onChange={(e) => setPickupBranch(e.target.value)}>
                    <option value="CN10">CN10</option>
                    <option value="CN03">CN03</option>
                    <option value="CNNB">CNNB</option>
                  </select>
                </div>
              )}
              <button type="submit" className="btn btn-primary">
                <Search size={14} /> {t('common.search')}
              </button>
            </div>
          </form>

          <div className="table-wrap mb-6">
            <table>
              <thead>
                <tr>
                  <th>{isEn ? 'Partner' : 'Đối tác'}</th>
                  <th>{isEn ? 'Title & Author' : 'Tên sách & Tác giả'}</th>
                  <th>{isEn ? 'Category' : 'Thể loại'}</th>
                  <th>{isEn ? 'Avail / Total' : 'Còn / Tổng'}</th>
                  <th>{isEn ? 'Loan days' : 'Hạn mượn'}</th>
                  <th style={{ textAlign: 'right' }}>{t('common.actions')}</th>
                </tr>
              </thead>
              <tbody>
                {(partnerCatalog.items || []).length === 0 ? (
                  <tr><td colSpan={6} className="text-muted">{t('common.empty')}</td></tr>
                ) : (
                  (partnerCatalog.items || []).map((b: any) => (
                    <tr key={b.id}>
                      <td className="mono font-bold" style={{ color: 'var(--accent-brass)' }}>{b.partner_code}</td>
                      <td>
                        <div className="font-bold">{b.title}</div>
                        <div className="text-xs text-secondary">{b.author} · <span className="mono">{b.isbn}</span></div>
                        {b.summary && <div className="text-xs text-muted mt-1">{b.summary}</div>}
                      </td>
                      <td className="text-xs">{b.category || '—'}</td>
                      <td className="mono font-bold">{b.available_copies} / {b.total_copies}</td>
                      <td className="mono text-xs">{b.loan_days}d</td>
                      <td style={{ textAlign: 'right' }}>
                        {isReader ? (
                          <button
                            className="btn btn-sm btn-primary"
                            disabled={!b.can_request}
                            onClick={() => requestFromCatalog(b)}
                          >
                            <ArrowRight size={13} /> {b.can_request ? (isEn ? 'Request ILL' : 'Mượn ILL') : (b.circuit_open ? 'OFFLINE' : 'OUT')}
                          </button>
                        ) : (
                          <span className="text-xs text-muted">{b.can_request ? 'AVAILABLE' : 'UNAVAILABLE'}</span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {isReader && (
            <form className="panel" onSubmit={submit}>
              <h3 className="mb-3">{isEn ? 'Custom ILL Request (Title not listed above)' : 'Gửi yêu cầu ILL thủ công (sách chưa có trong danh mục)'}</h3>
              <div className="grid-4 mb-3">
                <select className="select" value={form.partner_code} onChange={(e) => setForm({ ...form, partner_code: e.target.value })}>
                  <option value="ABC">ABC</option>
                  <option value="KTH">KTH</option>
                </select>
                <select className="select" value={form.branch_code} onChange={(e) => setForm({ ...form, branch_code: e.target.value })}>
                  <option value="CN10">CN10</option><option value="CN03">CN03</option><option value="CNNB">CNNB</option>
                </select>
                <input className="input" placeholder={isEn ? 'Book title' : 'Tên sách'} value={form.book_title} onChange={(e) => setForm({ ...form, book_title: e.target.value })} required />
                <input className="input" placeholder={isEn ? 'Author' : 'Tác giả'} value={form.book_author} onChange={(e) => setForm({ ...form, book_author: e.target.value })} required />
              </div>
              <div className="flex gap-2 wrap items-center">
                <input className="input mono" style={{ maxWidth: 240 }} placeholder="ISBN (optional)" value={form.isbn} onChange={(e) => setForm({ ...form, isbn: e.target.value })} />
                <button type="submit" className="btn btn-brass">{isEn ? 'Submit Custom Request' : 'Gửi yêu cầu'}</button>
              </div>
            </form>
          )}
        </div>
      )}

      {tab === 'requests' && (
        <div>
          {canTransition && (
            <div className="panel-subtle mb-3 flex gap-2 items-center wrap">
              <span className="text-xs font-bold">{isEn ? 'Rejection reason (when clicking REJECTED):' : 'Lý do từ chối (khi nhấn REJECTED):'}</span>
              <input className="input" style={{ maxWidth: 320 }} value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} placeholder="Partner out of stock..." />
            </div>
          )}
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Partner</th><th>User</th><th>Branch</th><th>Book</th><th>{t('common.status')}</th><th>{t('common.actions')}</th></tr></thead>
              <tbody>
                {items.length === 0 ? <tr><td colSpan={7} className="text-muted">{t('common.empty')}</td></tr> : items.map((r) => (
                  <tr key={r.id}>
                    <td className="mono">#{r.id}</td>
                    <td className="mono font-bold" style={{ color: 'var(--accent-brass)' }}>{r.partner_code}</td>
                    <td className="mono">{r.user_code}</td>
                    <td className="mono">{r.branch_code}</td>
                    <td>
                      <div className="font-bold">{r.book_title}</div>
                      <div className="text-xs text-muted">{r.book_author} {r.reject_reason ? `· Reason: ${r.reject_reason}` : ''}</div>
                    </td>
                    <td><StatusBadge status={r.status} /></td>
                    <td>
                      {canTransition && (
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
      )}

      {tab === 'orders' && isStaff && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Ref</th><th>Partner</th><th>Requester</th><th>Pickup</th><th>Book</th><th>{t('common.status')}</th><th>Note</th></tr></thead>
            <tbody>
              {partnerOrders.length === 0 ? <tr><td colSpan={7} className="text-muted">{t('common.empty')}</td></tr> : partnerOrders.map((o) => (
                <tr key={o.id}>
                  <td className="mono font-bold">{o.external_ref}</td>
                  <td className="mono">{o.partner_code}</td>
                  <td className="mono">{o.requester_code}</td>
                  <td className="mono">{o.pickup_branch_code}</td>
                  <td>
                    <div className="font-bold">{o.book_title}</div>
                    <div className="text-xs text-muted">{o.book_author}</div>
                  </td>
                  <td><StatusBadge status={o.status} /></td>
                  <td className="text-xs text-secondary">{o.note || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
