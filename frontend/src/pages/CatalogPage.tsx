import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Check, Copy as CopyIcon, Search, X } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

export const CatalogPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { user } = useAuth();
  const [q, setQ] = useState('');
  const [mode, setMode] = useState<'hybrid' | 'keyword' | 'semantic'>('hybrid');
  const [branch, setBranch] = useState('');
  const [category, setCategory] = useState('');
  const [data, setData] = useState<any>({ items: [], total: 0, categories: [] });
  const [selectedBook, setSelectedBook] = useState<any>(null);
  const [pickupBranch, setPickupBranch] = useState('CN10');
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [copiedKey, setCopiedKey] = useState('');

  const load = useCallback(async () => {
    const params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    params.set('mode', mode);
    if (branch) params.set('branch', branch);
    if (category) params.set('category', category);
    const res = await apiRequest(`/api/v1/books?${params.toString()}`);
    setData(res);
  }, [q, mode, branch, category]);

  useEffect(() => {
    load();
  }, [load]);

  const openDetail = async (bookId: number) => {
    const detail = await apiRequest(`/api/v1/books/${bookId}`);
    setSelectedBook(detail);
  };

  const handleReserve = async (bookId: number) => {
    setFlash(null);
    try {
      const res = await apiRequest(`/api/v1/books/${bookId}/reserve`, {
        method: 'POST',
        body: JSON.stringify({ pickup_branch_code: pickupBranch }),
      });
      setFlash({ type: 'ok', text: `OK: ${res.status}${res.copy_barcode ? ` (${res.copy_barcode})` : ''}` });
      await load();
      await openDetail(bookId);
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const copyCitation = async (key: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(''), 1800);
  };

  return (
    <div>
      <div className="page-header" style={{ marginBottom: 0, borderBottom: 'none', paddingBottom: 8 }}>
        <div>
          <div className="page-eyebrow">{t('catalog.eyebrow')}</div>
          <h1>{t('catalog.title')}</h1>
          <p className="page-desc">{t('catalog.subtitle')}</p>
        </div>
        <span className="mono text-sm text-secondary">
          {data.total} {t('catalog.results')}
        </span>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm btn-quiet" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      {/* Unboxed Archival Search Bar */}
      <form
        className="opac-search-bar"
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
            placeholder={t('catalog.placeholder')}
          />
        </div>
        <div>
          <label className="label">Mode</label>
          <select className="select" value={mode} onChange={(e) => setMode(e.target.value as any)}>
            <option value="hybrid">{t('catalog.modeHybrid')}</option>
            <option value="keyword">{t('catalog.modeKeyword')}</option>
            <option value="semantic">{t('catalog.modeSemantic')}</option>
          </select>
        </div>
        <div>
          <label className="label">{t('common.branch')}</label>
          <select className="select" value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">{t('common.all')}</option>
            <option value="CN10">CN10</option>
            <option value="CN03">CN03</option>
            <option value="CNNB">CNNB</option>
          </select>
        </div>
        <div className="flex gap-2" style={{ alignItems: 'flex-end' }}>
          <div style={{ minWidth: 150 }}>
            <label className="label">{isEn ? 'Category' : 'Thể loại'}</label>
            <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">{t('common.all')}</option>
              {(data.categories || []).map((c: string) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <button type="submit" className="btn btn-primary" aria-label={t('common.search')}>
            <Search size={15} />
          </button>
        </div>
      </form>

      {/* Ruled Archival Ledger Table (zero badge soup) */}
      <div className="table-wrap" style={{ borderTop: 'none' }}>
        <table>
          <thead>
            <tr>
              <th>{isEn ? 'Title & Bibliographic Info' : 'Nhan đề & Thư mục'}</th>
              <th>{isEn ? 'Subject' : 'Chủ đề'}</th>
              <th>CN10</th>
              <th>CN03</th>
              <th>CNNB</th>
              <th>{t('catalog.availableTotal')}</th>
              <th style={{ textAlign: 'right' }}>{t('common.actions')}</th>
            </tr>
          </thead>
          <tbody>
            {data.items.length === 0 ? (
              <tr><td colSpan={7} className="text-muted">{t('common.empty')}</td></tr>
            ) : data.items.map((item: any) => (
              <tr key={item.id}>
                <td>
                  <div className="font-serif font-bold" style={{ fontSize: '1.05rem', color: 'var(--ink-primary)' }}>
                    {item.title}
                  </div>
                  <div className="text-xs text-secondary mt-1">
                    {item.author} · <span className="mono">{item.isbn}</span>
                  </div>
                  {item.summary && (
                    <div className="text-xs text-muted mt-1" style={{ maxWidth: '58ch' }}>
                      {item.summary}
                    </div>
                  )}
                </td>
                <td className="cat-tag">{item.category || 'General'}</td>
                <td className="mono text-sm">{item.branch_stats?.CN10?.available ?? 0}/{item.branch_stats?.CN10?.total ?? 0}</td>
                <td className="mono text-sm">{item.branch_stats?.CN03?.available ?? 0}/{item.branch_stats?.CN03?.total ?? 0}</td>
                <td className="mono text-sm">{item.branch_stats?.CNNB?.available ?? 0}/{item.branch_stats?.CNNB?.total ?? 0}</td>
                <td>
                  <StatusBadge
                    status={item.total_available > 0 ? 'AVAILABLE' : 'ON_LOAN'}
                    label={`${item.total_available} / ${item.total_copies}`}
                  />
                </td>
                <td style={{ textAlign: 'right' }}>
                  <button className="btn btn-sm" onClick={() => openDetail(item.id)}>
                    {t('catalog.detail')}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selectedBook && (
        <div className="overlay-center" onClick={() => setSelectedBook(null)}>
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-4">
              <div>
                <div className="page-eyebrow mono">{selectedBook.isbn}</div>
                <h2 style={{ fontSize: '1.5rem' }}>{selectedBook.title}</h2>
                <div className="text-sm text-secondary mt-1">
                  {selectedBook.author} · {selectedBook.publisher} ({selectedBook.publish_year})
                </div>
              </div>
              <button className="btn btn-icon btn-quiet" onClick={() => setSelectedBook(null)} aria-label={t('common.close')}>
                <X size={16} />
              </button>
            </div>
            <p className="text-sm text-secondary" style={{ maxWidth: '66ch' }}>{selectedBook.summary}</p>

            {user && ['STUDENT', 'LECTURER'].includes(user.role) && (
              <div className="section-rule">
                <div className="label mb-2">{t('catalog.reserveTitle')}</div>
                {selectedBook.available_count > 0 ? (
                  <div className="flex gap-3 wrap items-center">
                    <select className="select" style={{ maxWidth: 200 }} value={pickupBranch} onChange={(e) => setPickupBranch(e.target.value)}>
                      <option value="CN10">CN10 (Quận 10)</option>
                      <option value="CN03">CN03 (Quận 3)</option>
                      <option value="CNNB">CNNB (Nhà Bè)</option>
                    </select>
                    <button className="btn btn-primary" onClick={() => handleReserve(selectedBook.id)}>
                      {t('catalog.reserveBtn')}
                    </button>
                  </div>
                ) : (
                  <div className="alert alert-err text-sm">{t('catalog.reserveBlocked')}</div>
                )}
              </div>
            )}

            <div className="section-rule">
              <div className="label mb-2">{t('catalog.cite')} (APA · IEEE · BibTeX)</div>
              <div style={{ borderTop: '1px solid var(--border-hairline)' }}>
                {(['apa', 'ieee', 'bibtex'] as const).map((fmt) => (
                  <div
                    key={fmt}
                    className="flex justify-between items-center gap-3"
                    style={{ padding: '10px 0', borderBottom: '1px solid var(--border-hairline)' }}
                  >
                    <div className="text-xs" style={{ whiteSpace: 'pre-wrap', flex: 1 }}>
                      <strong className="mono" style={{ color: 'var(--accent-brass)', marginRight: 10 }}>
                        {fmt.toUpperCase()}
                      </strong>
                      <span className={fmt === 'bibtex' ? 'mono' : ''}>{selectedBook.citations[fmt]}</span>
                    </div>
                    <button className="btn btn-sm" onClick={() => copyCitation(fmt, selectedBook.citations[fmt])}>
                      {copiedKey === fmt ? <Check size={13} /> : <CopyIcon size={13} />}
                      {copiedKey === fmt ? t('common.copied') : t('common.copy')}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="section-rule">
              <div className="label mb-2">{t('catalog.copiesTitle')}</div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Barcode</th><th>{t('common.branch')}</th><th>Shelf</th><th>{t('common.status')}</th></tr></thead>
                  <tbody>
                    {selectedBook.copies.map((c: any) => (
                      <tr key={c.id}>
                        <td className="mono font-bold">{c.barcode}</td>
                        <td className="mono">{c.branch_code}</td>
                        <td>{c.shelf_location || '—'}</td>
                        <td><StatusBadge status={c.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="section-rule">
              <div className="label mb-2">{t('catalog.queueTitle')}</div>
              {selectedBook.queue.length === 0 ? (
                <div className="text-sm text-muted">{t('common.empty')}</div>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>#</th><th>User</th><th>Role</th><th>Pickup</th><th>{t('common.status')}</th></tr></thead>
                    <tbody>
                      {selectedBook.queue.map((qItem: any, idx: number) => (
                        <tr key={qItem.id}>
                          <td className="mono">{idx + 1}</td>
                          <td className="mono">{qItem.user_code}</td>
                          <td>{qItem.user_role}</td>
                          <td className="mono">{qItem.pickup_branch_code}</td>
                          <td><StatusBadge status={qItem.status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
