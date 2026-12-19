import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { CheckCheck } from 'lucide-react';
import { apiRequest, formatDateTimeLocal } from '../lib/api';
import { useAuth } from '../context/AuthContext';

export const NotificationsPage: React.FC = () => {
  const { i18n, t } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const { refreshNotificationsCount } = useAuth();
  const [data, setData] = useState<any>(null);

  const load = useCallback(async () => {
    const res = await apiRequest('/api/v1/notifications');
    setData(res);
    refreshNotificationsCount();
  }, [refreshNotificationsCount]);

  useEffect(() => {
    load();
  }, [load]);

  const markAll = async () => {
    await apiRequest('/api/v1/notifications/read', { method: 'POST' });
    load();
  };

  const togglePref = async (key: 'in_app_enabled' | 'email_enabled' | 'sms_enabled') => {
    const next = { ...data.preferences, [key]: !data.preferences[key] };
    await apiRequest('/api/v1/notifications/preferences', {
      method: 'PUT',
      body: JSON.stringify(next),
    });
    load();
  };

  if (!data) return <div className="text-muted">{t('common.loading')}</div>;

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">Outbox Multi-Channel</div>
          <h1>{isEn ? 'Notifications & Preferences' : 'Thông báo & Tùy chọn kênh'}</h1>
        </div>
        <button className="btn btn-primary" onClick={markAll}>
          <CheckCheck size={15} /> {isEn ? 'Mark all read' : 'Đánh dấu đã đọc'}
        </button>
      </div>

      <div className="grid-3 mb-4">
        <div style={{ gridColumn: 'span 2' }}>
          <h3 className="mb-3">{isEn ? 'Notification Feed' : 'Danh sách thông báo'}</h3>
          {data.items.length === 0 ? <div className="text-muted text-sm">{t('common.empty')}</div> : (
            <div style={{ borderTop: '1px solid var(--border-ink)' }}>
              {data.items.map((n: any) => (
                <div
                  key={n.id}
                  style={{
                    padding: '14px 0 14px 14px',
                    borderBottom: '1px solid var(--border-hairline)',
                    borderLeft: n.is_read ? '2px solid transparent' : '2px solid var(--accent-brass)',
                  }}
                >
                  <div className="flex justify-between items-center gap-2">
                    <span className="font-bold text-sm">{isEn ? n.title_en : n.title_vi}</span>
                    <span className="text-xs mono text-muted">{formatDateTimeLocal(n.created_at, i18n.language)}</span>
                  </div>
                  <div className="text-xs text-secondary mt-1">{isEn ? n.body_en : n.body_vi}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="panel">
          <h3 className="mb-3">{isEn ? 'Delivery Channels' : 'Kênh nhận thông báo'}</h3>
          {(['in_app_enabled', 'email_enabled', 'sms_enabled'] as const).map((k) => (
            <label key={k} className="flex justify-between items-center mb-3" style={{ cursor: 'pointer' }}>
              <span className="text-sm font-bold">{k.replace('_enabled', '').toUpperCase()}</span>
              <input type="checkbox" checked={data.preferences[k]} onChange={() => togglePref(k)} />
            </label>
          ))}
        </div>
      </div>
    </div>
  );
};
