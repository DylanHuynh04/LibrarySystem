import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ExternalLink, Plus, X } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

export const InventoryPage: React.FC = () => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [copies, setCopies] = useState<any[]>([]);
  const [branches, setBranches] = useState<any[]>([]);
  const [partners, setPartners] = useState<any[]>([]);
  const [selectedLoc, setSelectedLoc] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [form, setForm] = useState({ isbn: '', title: '', author: '', branch_code: user?.branch_code || 'CN10', barcode: '', shelf_location: '', category: '' });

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

  const addBook = async (e: React.FormEvent) => {
    e.preventDefault();
    setFlash(null);
    try {
      await apiRequest('/api/v1/inventory/books', { method: 'POST', body: JSON.stringify(form) });
      setFlash({ type: 'ok', text: `Added ${form.barcode}` });
      setForm({ ...form, barcode: '' });
      load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const markLost = async (copyId: number) => {
    setFlash(null);
    try {
      await apiRequest(`/api/v1/copies/${copyId}/lost`, { method: 'POST', body: JSON.stringify({ note: 'Inventory audit' }) });
      setFlash({ type: 'ok', text: 'Marked LOST' });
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

      <div className="panel mb-4">
        <h3 className="mb-3">{t('inventory.branchesTitle')}</h3>
        <div className="grid-4">
          {branches.map((b) => (
            <div
              key={b.code}
              className="panel-subtle"
              style={{
                cursor: 'pointer',
                borderColor: selectedLoc?.code === b.code ? 'var(--brand-oxford)' : undefined,
              }}
              onClick={() => setSelectedLoc(b)}
            >
              <div className="mono font-bold" style={{ color: 'var(--brand-oxford)' }}>{b.code}</div>
              <div className="font-bold mt-2">{b.name}</div>
              <div className="text-xs text-secondary mt-2">{b.address}</div>
              <div className="text-xs text-muted mt-2">{b.opening_hours}</div>
              <a
                className="btn btn-sm mt-3"
                href={`https://www.google.com/maps/search/?api=1&query=${b.latitude},${b.longitude}`}
                target="_blank"
                rel="noreferrer"
                onClick={(e) => e.stopPropagation()}
              >
                <ExternalLink size={12} /> {t('inventory.directions')}
              </a>
            </div>
          ))}
          {partners.map((p) => (
            <div
              key={p.code}
              className="panel-subtle"
              style={{
                cursor: 'pointer',
                borderColor: selectedLoc?.code === p.code ? 'var(--brand-oxford)' : 'var(--accent-brass)',
              }}
              onClick={() => setSelectedLoc(p)}
            >
              <div className="flex justify-between items-center">
                <span className="mono font-bold" style={{ color: 'var(--accent-brass)' }}>{p.code}</span>
                <StatusBadge status={p.circuit_open ? 'CIRCUIT_OPEN' : p.status} />
              </div>
              <div className="font-bold mt-2">{p.name}</div>
              <div className="text-xs text-secondary mt-2">{p.address}</div>
              <a
                className="btn btn-sm mt-3"
                href={`https://www.google.com/maps/search/?api=1&query=${p.latitude},${p.longitude}`}
                target="_blank"
                rel="noreferrer"
                onClick={(e) => e.stopPropagation()}
              >
                <ExternalLink size={12} /> {t('inventory.directions')}
              </a>
            </div>
          ))}
        </div>
        {selectedLoc && (
          <div className="mt-4" style={{ borderRadius: 8, overflow: 'hidden', border: '1px solid var(--border-hairline)' }}>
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
        <form className="panel mb-4" onSubmit={addBook}>
          <h3 className="mb-3">{t('inventory.addTitle')}</h3>
          <div className="grid-4 mb-3">
            <input className="input mono" placeholder="ISBN" value={form.isbn} onChange={(e) => setForm({ ...form, isbn: e.target.value })} required />
            <input className="input" placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
            <input className="input" placeholder="Author" value={form.author} onChange={(e) => setForm({ ...form, author: e.target.value })} required />
            <input className="input mono" placeholder="Barcode (CN10-9999)" value={form.barcode} onChange={(e) => setForm({ ...form, barcode: e.target.value })} required />
          </div>
          <div className="flex gap-2 wrap items-center">
            <select className="select" style={{ maxWidth: 140 }} value={form.branch_code} onChange={(e) => setForm({ ...form, branch_code: e.target.value })}>
              <option value="CN10">CN10</option><option value="CN03">CN03</option><option value="CNNB">CNNB</option>
            </select>
            <input className="input" style={{ maxWidth: 180 }} placeholder="Shelf location" value={form.shelf_location} onChange={(e) => setForm({ ...form, shelf_location: e.target.value })} />
            <input className="input" style={{ maxWidth: 180 }} placeholder="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            <button type="submit" className="btn btn-primary"><Plus size={14} /> Add</button>
          </div>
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
                    <button className="btn btn-sm btn-danger" onClick={() => markLost(c.id)}>{t('inventory.markLost')}</button>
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
