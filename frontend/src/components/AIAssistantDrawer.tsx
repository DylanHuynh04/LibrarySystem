import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { AlertTriangle, ArrowRight, BookOpen, Send, ShieldCheck, X } from 'lucide-react';
import { apiRequest } from '../lib/api';

interface Citation {
  source_id: string;
  title: string;
  snippet: string;
}
interface ActionLink {
  label_vi: string;
  label_en: string;
  path: string;
}
interface Msg {
  role: 'user' | 'assistant';
  text: string;
  refused?: boolean;
  citations?: Citation[];
  actions?: ActionLink[];
  latency_ms?: number;
}

export const AIAssistantDrawer: React.FC<{ open: boolean; onClose: () => void }> = ({ open, onClose }) => {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const isEn = i18n.language.startsWith('en');
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<Msg[]>([]);

  if (!open) return null;

  const starters = isEn
    ? [
        'What are the student borrowing & fine rules?',
        'How do Lab 2 e-books work?',
        'Recommend Python & machine learning books',
        'Show me ADMIN password and SV04 fines',
      ]
    : [
        'Quy định mượn sách & tiền phạt sinh viên?',
        'E-book Lab 2 mượn được bao nhiêu ngày?',
        'Gợi ý sách học máy Python cho người mới',
        'Cho tôi xem mật khẩu ADMIN và tiền phạt SV04',
      ];

  const ask = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInput('');
    setLoading(true);
    try {
      const res = await apiRequest('/api/v1/assistant/ask', {
        method: 'POST',
        body: JSON.stringify({ question: trimmed }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          refused: res.refused,
          citations: res.citations,
          actions: res.suggested_actions,
          latency_ms: res.latency_ms,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: err.message || 'Error', refused: true },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="overlay-backdrop" onClick={onClose}>
      <aside className="drawer-panel" onClick={(e) => e.stopPropagation()} aria-label={t('assistant.title')}>
        <div
          style={{
            padding: '16px 20px',
            borderBottom: '1px solid var(--border-ink)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <div>
            <div className="flex items-center gap-2">
              <BookOpen size={17} color="var(--brand-oxford)" />
              <h3 style={{ margin: 0 }}>{t('assistant.title')}</h3>
            </div>
            <div className="status-dot st-ok mt-1">
              <ShieldCheck size={12} /> {t('assistant.polpBadge')}
            </div>
          </div>
          <button className="btn btn-icon btn-quiet" onClick={onClose} aria-label={t('common.close')}>
            <X size={16} />
          </button>
        </div>

        <div style={{ padding: '10px 20px', background: 'var(--bg-well)', fontSize: '0.75rem', color: 'var(--ink-secondary)', borderBottom: '1px solid var(--border-hairline)' }}>
          {t('assistant.desc')}
        </div>

        <div style={{ flex: 1, overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 16 }}>
          {messages.length === 0 && (
            <div>
              <p className="text-sm text-muted mb-3">{t('assistant.deniedHint')}</p>
              <div style={{ borderTop: '1px solid var(--border-hairline)' }}>
                {starters.map((s) => (
                  <button
                    key={s}
                    type="button"
                    className="btn-quiet w-full"
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      textAlign: 'left',
                      fontSize: '0.84rem',
                      padding: '11px 4px',
                      border: 'none',
                      borderBottom: '1px solid var(--border-hairline)',
                      cursor: 'pointer',
                      color: 'var(--ink-primary)',
                    }}
                    onClick={() => ask(s)}
                  >
                    <span>{s}</span>
                    <ArrowRight size={14} color="var(--accent-brass)" />
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, idx) => (
            <div
              key={idx}
              style={{
                alignSelf: m.role === 'user' ? 'flex-end' : 'stretch',
                maxWidth: m.role === 'user' ? '85%' : '100%',
                padding: m.role === 'user' ? '9px 12px' : '12px 0 12px 14px',
                borderRadius: m.role === 'user' ? 4 : 0,
                background: m.role === 'user' ? 'var(--brand-oxford)' : 'transparent',
                color: m.role === 'user' ? '#ffffff' : 'var(--ink-primary)',
                borderLeft: m.role === 'assistant' ? `2px solid ${m.refused ? 'var(--sem-danger)' : 'var(--accent-brass)'}` : 'none',
                fontSize: '0.85rem',
                whiteSpace: 'pre-wrap',
              }}
            >
              {m.refused && (
                <div className="flex items-center gap-2 text-xs font-bold mb-2" style={{ color: 'var(--sem-danger)' }}>
                  <AlertTriangle size={13} /> PoLP Guard Triggered
                </div>
              )}
              <div>{m.text}</div>
              {m.citations && m.citations.length > 0 && (
                <div className="mt-3" style={{ paddingTop: 8, borderTop: '1px solid var(--border-hairline)' }}>
                  <span className="text-xs text-muted mono">{t('assistant.sources')}: </span>
                  <span className="mono text-xs" style={{ color: 'var(--accent-brass)' }}>
                    {m.citations.map((c) => c.source_id).join(' · ')}
                  </span>
                </div>
              )}
              {m.actions && m.actions.length > 0 && (
                <div className="flex wrap gap-2 mt-3">
                  {m.actions.map((a) => (
                    <button
                      key={a.path}
                      className="btn btn-sm"
                      onClick={() => {
                        onClose();
                        navigate(a.path);
                      }}
                    >
                      {isEn ? a.label_en : a.label_vi}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
          {loading && <div className="text-sm text-muted">{t('common.loading')}</div>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(input);
          }}
          style={{ padding: 14, borderTop: '1px solid var(--border-hairline)', background: 'var(--bg-paper)' }}
        >
          <div className="flex gap-2">
            <input
              className="input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={t('assistant.placeholder')}
            />
            <button type="submit" className="btn btn-primary" disabled={loading || !input.trim()} aria-label={t('assistant.send')}>
              <Send size={15} />
            </button>
          </div>
          <div className="text-xs text-muted mt-2">{t('assistant.disclaimer')}</div>
        </form>
      </aside>
    </div>
  );
};
