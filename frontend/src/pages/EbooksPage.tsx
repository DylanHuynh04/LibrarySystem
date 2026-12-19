import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { BookOpen, RefreshCw, ShieldAlert, X } from 'lucide-react';
import { apiRequest, formatDateTimeLocal } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/StatusBadge';

export const EbooksPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const { user } = useAuth();
  const [data, setData] = useState<any>({ items: [], limits: null });
  const [flash, setFlash] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [reader, setReader] = useState<any>(null);

  const load = useCallback(async () => {
    const res = await apiRequest('/api/v1/ebooks');
    setData(res);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const act = async (path: string, method = 'POST') => {
    setFlash(null);
    try {
      await apiRequest(path, { method });
      setFlash({ type: 'ok', text: 'OK' });
      await load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const openReader = async (id: number) => {
    try {
      const res = await apiRequest(`/api/v1/ebooks/${id}/read`);
      setReader(res);
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const syncABC = async () => {
    setFlash(null);
    try {
      const res = await apiRequest('/api/v1/ebooks/partner/ABC/sync', { method: 'POST' });
      setFlash({ type: res.status === 'OK' ? 'ok' : 'err', text: res.message });
      await load();
    } catch (err: any) {
      setFlash({ type: 'err', text: err.message });
    }
  };

  const isStaff = user && ['ADMIN', 'INVENTORY', 'LIBRARIAN'].includes(user.role);
  const isReader = user && ['STUDENT', 'LECTURER'].includes(user.role);

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">{t('ebooks.eyebrow')}</div>
          <h1>{t('ebooks.title')}</h1>
          <p className="page-desc">{t('ebooks.subtitle')}</p>
        </div>
        <div className="flex gap-2 wrap">
          {data.limits && (
            <span className="badge badge-brass mono">
              {t('ebooks.limits')}: {data.limits.loan_days} {t('ebooks.days')} · {data.limits.max_concurrent_loans} {t('ebooks.concurrent')} · {data.limits.max_renewals} {t('ebooks.renewals')}
            </span>
          )}
          {isStaff && (
            <button className="btn btn-sm" onClick={syncABC}>
              <RefreshCw size={14} /> {t('ebooks.syncBtn')}
            </button>
          )}
        </div>
      </div>

      {flash && (
        <div className={`alert ${flash.type === 'ok' ? 'alert-ok' : 'alert-err'} mb-4`}>
          <span>{flash.text}</span>
          <button className="btn btn-sm" onClick={() => setFlash(null)}><X size={13} /></button>
        </div>
      )}

      <div className="grid-2">
        {data.items.map((eb: any) => (
          <article key={eb.id} className="panel" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', borderTop: '3px solid var(--accent-brass)' }}>
            <div>
              <div className="flex justify-between items-center gap-2 mb-2 wrap">
                <span className="badge badge-neutral mono">{eb.format}</span>
                <div className="flex gap-2">
                  {eb.source_partner_code && (
                    <span className="badge badge-held mono">{eb.source_partner_code}</span>
                  )}
                  {!eb.partner_available && (
                    <span className="badge badge-danger"><ShieldAlert size={12} /> {t('ebooks.partnerDown')}</span>
                  )}
                </div>
              </div>
              <h2 style={{ fontSize: '1.25rem' }}>{eb.title}</h2>
              <div className="text-xs text-secondary mt-2">{eb.author} · <span className="mono">{eb.isbn}</span></div>
              <p className="text-sm text-secondary mt-3">{eb.summary}</p>
            </div>

            <div style={{ marginTop: 16, paddingTop: 12, borderTop: '1px solid var(--border-hairline)' }}>
              <div className="flex justify-between items-center mb-3 text-sm">
                <span>
                  {t('ebooks.licenses')}:{' '}
                  <strong className="mono" style={{ color: eb.available_licenses > 0 ? 'var(--st-ok)' : 'var(--st-danger)' }}>
                    {eb.available_licenses} / {eb.total_licenses}
                  </strong>
                </span>
                <span className="text-muted mono">{t('ebooks.queue')}: {eb.queue_count}</span>
              </div>

              {eb.my_loan && (
                <div className="alert alert-ok mb-3 text-xs">
                  <span>Active · Due: <strong className="mono">{formatDateTimeLocal(eb.my_loan.due_at, i18n.language)}</strong></span>
                  <span className="mono">Renewed {eb.my_loan.renew_count}x</span>
                </div>
              )}
              {eb.my_hold && (
                <div className="alert alert-info mb-3 text-xs">
                  <span>Waitlist: <StatusBadge status={eb.my_hold.status} /></span>
                  {eb.my_hold.expires_at && <span className="mono">{formatDateTimeLocal(eb.my_hold.expires_at, i18n.language)}</span>}
                </div>
              )}

              {isReader && (
                <div className="flex gap-2 wrap">
                  {eb.my_loan ? (
                    <>
                      <button className="btn btn-primary btn-sm" onClick={() => openReader(eb.id)}>
                        <BookOpen size={13} /> {t('ebooks.read')}
                      </button>
                      <button className="btn btn-sm" onClick={() => act(`/api/v1/ebook-loans/${eb.my_loan.id}/renew`)}>
                        {t('ebooks.renew')}
                      </button>
                      <button className="btn btn-sm btn-danger" onClick={() => act(`/api/v1/ebook-loans/${eb.my_loan.id}/return`)}>
                        {t('ebooks.returnBtn')}
                      </button>
                    </>
                  ) : eb.available_licenses > 0 || eb.my_hold?.status === 'READY' ? (
                    <button
                      className="btn btn-primary btn-sm"
                      disabled={!eb.partner_available}
                      onClick={() => act(`/api/v1/ebooks/${eb.id}/borrow`)}
                    >
                      {t('ebooks.borrow')}
                    </button>
                  ) : !eb.my_hold ? (
                    <button className="btn btn-brass btn-sm" onClick={() => act(`/api/v1/ebooks/${eb.id}/waitlist`)}>
                      {t('ebooks.joinQueue')}
                    </button>
                  ) : null}
                </div>
              )}
            </div>
          </article>
        ))}
      </div>

      {reader && (
        <div className="overlay-center" onClick={() => setReader(null)}>
          <div className="modal-panel" style={{ maxWidth: 840 }} onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-3">
              <div>
                <div className="page-eyebrow">Signed Reader URL (TTL: {reader.signed_access.ttl_minutes}m)</div>
                <h2>{reader.title}</h2>
              </div>
              <button className="btn btn-icon" onClick={() => setReader(null)}><X size={16} /></button>
            </div>
            <div className="reader-sheet">
              <div className="watermark-stamp">
                <span>{reader.signed_access.watermark}</span>
                <span>Due: {formatDateTimeLocal(reader.due_at, i18n.language)}</span>
              </div>
              {reader.content_preview}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
