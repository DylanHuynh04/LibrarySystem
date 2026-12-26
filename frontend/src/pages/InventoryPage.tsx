import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { CheckCircle2, ExternalLink, Plus, X } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

export const InventoryPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { user } = useAuth();
  const [copies, setCopies] = useState<any[]>([]);
  const [branches, setBranches] = useState<any[]>([]);
  const [partners, setPartners] = useState<any[]>([]);
  const [selectedLoc, setSelectedLoc] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [form, setForm] = useState({
    isbn: '',
    title: '',
    author: '',
    branch_code: user?.branch_code || 'CN10',
    barcode: '',
    shelf_location: '',
    category: '',
  });
  const [reviewAdd, setReviewAdd] = useState(false);
  const [addSubmitting, setAddSubmitting] = useState(false);

  const [lostTargetId, setLostTargetId] = useState<number | null>(null);
  const [lostNote, setLostNote] = useState('');

  const isLibrarian = user?.role === 'LIBRARIAN';

  const load = useCallback(async () => {
    const qs = statusFilter ? `?status=${statusFilter}` : '';
    const [cp, br, pt] = await Promise.all([
      apiRequest(`/api/v1/inventory/copies${qs}`),
      apiRequest('/api/v1/branches'),
      apiRequest('/api/v1/partners'),
    ]);
    setCopies(cp.items || []);
    setBranches(br);
    setPartners(pt);
    setSelectedLoc((prev: any) => prev || br[0] || null);
  }, [statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const validateAddBook = (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    const isbnNorm = form.isbn.replace(/[-\s]/g, '').toUpperCase();
    if (![10, 13].includes(isbnNorm.length) || !/^\d{9,12}[\dX]$/.test(isbnNorm)) {
      setFlash({
        type: 'err',
        text: isEn ? 'ISBN must be valid 10 or 13 characters.' : 'ISBN phải đúng chuẩn 10 hoặc 13 chữ số.',
      });
      return;
    }
    const cleanBarcode = form.barcode.trim().toUpperCase();
    const expectedPrefix = `${form.branch_code}-`;
    if (!cleanBarcode.startsWith(expectedPrefix) || !/^[A-Z0-9]+-[A-Z0-9]{2,12}$/.test(cleanBarcode)) {
      setFlash({
        type: 'err',
        text: isEn
          ? `Barcode must start with '${expectedPrefix}' followed by 2-12 alphanumeric characters.`
          : `Mã vạch phải bắt đầu bằng '${expectedPrefix}' và gồm 2-12 ký tự chữ/số.`,
      });
      return;
    }
    setReviewAdd(true);
  };

  const confirmAddBook = async () => {
    if (addSubmitting) return;
    setFlash(null);
    setAddSubmitting(true);
    try {
      await apiRequest('/api/v1/inventory/books', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          barcode: form.barcode.trim().toUpperCase(),
        }),
      });
      setFlash({ type: 'ok', text: `Added ${form.barcode.trim().toUpperCase()}` });
      setForm({ ...form, barcode: '' });
      setReviewAdd(false);
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    } finally {
      setAddSubmitting(false);
    }
  };

  const confirmMarkLost = async (copyId: number) => {
    if (!lostNote.trim()) {
      setFlash({
        type: 'err',
        text: isEn ? 'Please enter an audit note before marking LOST.' : 'Vui lòng nhập ghi chú kiểm kê trước khi báo thất lạc.',
      });
      return;
    }
    setFlash(null);
    try {
      await apiRequest(`/api/v1/copies/${copyId}/lost`, {
        method: 'POST',
        body: JSON.stringify({ note: lostNote.trim() }),
      });
      setFlash({ type: 'ok', text: 'Marked LOST' });
      setLostTargetId(null);
      setLostNote('');
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">{t('inventory.eyebrow')}</div>
          <h1>{t('inventory.title')}</h1>
        </div>
        <select className="select" style={{ maxWidth: 190 }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">{t('common.all')}</option>
          {['AVAILABLE', 'HELD', 'ON_LOAN', 'IN_TRANSIT', 'LOST'].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      <div className="mb-6">
        <h3 className="mb-3">{t('inventory.branchesTitle')}</h3>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Code</th><th>Name</th><th>Address</th><th>{t('common.status')}</th><th style={{ textAlign: 'right' }}>Map</th></tr></thead>
            <tbody>
              {branches.map((b) => (
                <tr
                  key={b.code}
                  style={{
                    cursor: 'pointer',
                    background: selectedLoc?.code === b.code ? 'var(--brand-oxford-tint)' : undefined,
                  }}
                  onClick={() => setSelectedLoc(b)}
                >
                  <td className="mono font-bold" style={{ color: 'var(--brand-oxford)' }}>{b.code}</td>
                  <td className="font-bold">{b.name}</td>
                  <td className="text-sm text-secondary">{b.address}</td>
                  <td><StatusBadge status="ACTIVE" /></td>
                  <td style={{ textAlign: 'right' }}>
                    <a
                      className="btn btn-sm"
                      href={`https://www.google.com/maps/search/?api=1&query=${b.latitude},${b.longitude}`}
                      target="_blank"
                      rel="noreferrer"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <ExternalLink size={12} /> {t('inventory.directions')}
                    </a>
                  </td>
                </tr>
              ))}
              {partners.map((p) => (
                <tr
                  key={p.code}
                  style={{
                    cursor: 'pointer',
                    background: selectedLoc?.code === p.code ? 'var(--brand-oxford-tint)' : undefined,
                  }}
                  onClick={() => setSelectedLoc(p)}
                >
                  <td className="mono font-bold" style={{ color: 'var(--accent-brass)' }}>{p.code}</td>
                  <td className="font-bold">{p.name}</td>
                  <td className="text-sm text-secondary">{p.address}</td>
                  <td><StatusBadge status={p.circuit_open ? 'CIRCUIT_OPEN' : p.status} /></td>
                  <td style={{ textAlign: 'right' }}>
                    <a
                      className="btn btn-sm"
                      href={`https://www.google.com/maps/search/?api=1&query=${p.latitude},${p.longitude}`}
                      target="_blank"
                      rel="noreferrer"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <ExternalLink size={12} /> {t('inventory.directions')}
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {selectedLoc && (
          <div className="mt-3" style={{ border: '1px solid var(--border-hairline)', overflow: 'hidden' }}>
            <iframe
              title={`Map ${selectedLoc.name}`}
              width="100%"
              height="240"
              style={{ border: 0, display: 'block' }}
              loading="lazy"
              src={`https://www.openstreetmap.org/export/embed.html?bbox=${selectedLoc.longitude - 0.01},${selectedLoc.latitude - 0.008},${selectedLoc.longitude + 0.01},${selectedLoc.latitude + 0.008}&layer=mapnik&marker=${selectedLoc.latitude},${selectedLoc.longitude}`}
            />
          </div>
        )}
      </div>

      {user && ['ADMIN', 'INVENTORY', 'LIBRARIAN'].includes(user.role) && (
        <form className="panel mb-4" onSubmit={validateAddBook}>
          <h3 className="mb-3">{t('inventory.addTitle')}</h3>
          <div className="grid-4 mb-3">
            <input
              className="input mono"
              placeholder="ISBN (10 or 13 digits)"
              value={form.isbn}
              onChange={(e) => {
                setForm({ ...form, isbn: e.target.value });
                setReviewAdd(false);
              }}
              required
            />
            <input
              className="input"
              placeholder={isEn ? 'Title' : 'Tên sách'}
              value={form.title}
              onChange={(e) => {
                setForm({ ...form, title: e.target.value });
                setReviewAdd(false);
              }}
              required
            />
            <input
              className="input"
              placeholder={isEn ? 'Author' : 'Tác giả'}
              value={form.author}
              onChange={(e) => {
                setForm({ ...form, author: e.target.value });
                setReviewAdd(false);
              }}
              required
            />
            <input
              className="input mono"
              placeholder={`Barcode (${form.branch_code}-0017)`}
              value={form.barcode}
              onChange={(e) => {
                setForm({ ...form, barcode: e.target.value });
                setReviewAdd(false);
              }}
              required
            />
          </div>
          <div className="flex gap-2 wrap items-center">
            <select
              className="select"
              style={{ maxWidth: 140 }}
              value={form.branch_code}
              disabled={isLibrarian}
              onChange={(e) => {
                setForm({ ...form, branch_code: e.target.value });
                setReviewAdd(false);
              }}
            >
              <option value="CN10">CN10</option><option value="CN03">CN03</option><option value="CNNB">CNNB</option>
            </select>
            <input className="input" style={{ maxWidth: 180 }} placeholder={isEn ? 'Shelf location' : 'Vị trí kệ'} value={form.shelf_location} onChange={(e) => setForm({ ...form, shelf_location: e.target.value })} />
            <input className="input" style={{ maxWidth: 180 }} placeholder={isEn ? 'Category' : 'Thể loại'} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            {!reviewAdd && (
              <button type="submit" className="btn btn-brass"><Plus size={14} /> {isEn ? 'Step 1: Review' : 'Bước 1: Kiểm tra'}</button>
            )}
          </div>

          {reviewAdd && (
            <div className="alert alert-info mt-3" style={{ flexDirection: 'column', alignItems: 'stretch', gap: 8 }}>
              <div className="text-xs">
                <strong>{isEn ? 'Confirm new copy entry:' : 'Xác nhận nhập bản sách:'}</strong>{' '}
                <span className="mono">{form.barcode.trim().toUpperCase()}</span> · {form.title} ({form.author}) · ISBN <span className="mono">{form.isbn}</span> · {form.branch_code}
              </div>
              <div className="flex gap-2">
                <button type="button" className="btn btn-primary" disabled={addSubmitting} onClick={confirmAddBook}>
                  <CheckCircle2 size={14} /> {addSubmitting ? t('common.loading') : (isEn ? 'Step 2: Confirm Add' : 'Bước 2: Xác nhận nhập kho')}
                </button>
                <button type="button" className="btn" onClick={() => setReviewAdd(false)}>{t('common.cancel')}</button>
              </div>
            </div>
          )}
        </form>
      )}

      <div className="table-wrap">
        <table>
          <thead><tr><th>Barcode</th><th>Book</th><th>Branch</th><th>Shelf</th><th>{t('common.status')}</th><th></th></tr></thead>
          <tbody>
            {copies.map((c) => (
              <tr key={c.id}>
                <td className="mono font-bold">{c.barcode}</td>
                <td>{c.book_title}</td>
                <td className="mono">{c.branch_code}</td>
                <td>{c.shelf_location || '—'}</td>
                <td><StatusBadge status={c.status} /></td>
                <td>
                  {c.status === 'AVAILABLE' && user && ['ADMIN', 'INVENTORY', 'LIBRARIAN'].includes(user.role) && (
                    lostTargetId === c.id ? (
                      <div className="flex gap-2 items-center">
                        <input
                          className="input"
                          style={{ maxWidth: 160, padding: '4px 8px' }}
                          placeholder={isEn ? 'Audit note...' : 'Ghi chú kiểm kê...'}
                          value={lostNote}
                          onChange={(e) => setLostNote(e.target.value)}
                        />
                        <button className="btn btn-sm btn-danger" onClick={() => confirmMarkLost(c.id)}>{t('common.save')}</button>
                        <button className="btn btn-sm" onClick={() => { setLostTargetId(null); setLostNote(''); }}>{t('common.cancel')}</button>
                      </div>
                    ) : (
                      <button className="btn btn-sm btn-danger" onClick={() => { setLostTargetId(c.id); setLostNote(''); }}>{t('inventory.markLost')}</button>
                    )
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
