import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Download } from 'lucide-react';
import { apiRequest, formatMoney, getToken } from '../lib/api';

export const AnalyticsPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const isEn = i18n.language.startsWith('en');
  const [branch, setBranch] = useState('');
  const [data, setData] = useState<any>(null);

  const load = useCallback(async () => {
    const qs = branch ? `?branch=${branch}` : '';
    setData(await apiRequest(`/api/v1/analytics/dashboard${qs}`));
  }, [branch]);

  useEffect(() => {
    load();
  }, [load]);

  const exportCsv = async () => {
    const res = await fetch(`/api/v1/reports/fines/export${branch ? `?branch=${branch}` : ''}`, {
      headers: { Authorization: `Bearer ${getToken() || ''}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'fines_report.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!data) return <div className="text-muted">{t('common.loading')}</div>;

  const invData = Object.entries(data.inventory).map(([status, count]) => ({ status, count }));

  return (
    <div>
      <div className="page-header" style={{ marginBottom: 0, borderBottom: 'none', paddingBottom: 16 }}>
        <div>
          <div className="page-eyebrow">{t('analytics.eyebrow')}</div>
          <h1>{t('analytics.title')}</h1>
        </div>
        <div className="flex gap-2">
          <select className="select" style={{ maxWidth: 140 }} value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">{t('common.all')}</option>
            <option value="CN10">CN10</option><option value="CN03">CN03</option><option value="CNNB">CNNB</option>
          </select>
          <button className="btn btn-brass" onClick={exportCsv}>
            <Download size={14} /> {t('analytics.exportCsv')}
          </button>
        </div>
      </div>

      {/* Single Ruled Annual-Report KPI Strip (replaces 5 boxed KPI cards) */}
      <div className="kpi-strip mb-6">
        <div className="kpi-cell">
          <div className="kpi-label">{isEn ? 'Total Copies' : 'Tổng bản sách'}</div>
          <div className="kpi-value">{data.total_copies}</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">{isEn ? 'Active Holds' : 'Giữ chỗ chờ'}</div>
          <div className="kpi-value">{data.active_holds_count}</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">{isEn ? 'Overdue Loans' : 'Quá hạn'}</div>
          <div className="kpi-value" style={{ color: data.overdue_count > 0 ? 'var(--sem-danger)' : undefined }}>
            {data.overdue_count}
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">{isEn ? 'In Transit' : 'Vận chuyển'}</div>
          <div className="kpi-value">{data.in_transit_transfers}</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">{isEn ? 'Unpaid Fines' : 'Phạt chưa thu'}</div>
          <div className="kpi-value" style={{ fontSize: '1.45rem' }}>
            {formatMoney(data.unpaid_fine_amount, i18n.language)}
          </div>
        </div>
      </div>

      <div className="grid-2 mb-6">
        <div>
          <h3 className="mb-3">{t('analytics.invTitle')}</h3>
          <div style={{ width: '100%', height: 240, borderTop: '1px solid var(--border-hairline)', paddingTop: 12 }}>
            <ResponsiveContainer>
              <BarChart data={invData}>
                <CartesianGrid strokeDasharray="2 3" stroke="var(--border-hairline)" vertical={false} />
                <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="count" fill="#183654" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div>
          <h3 className="mb-3">{t('analytics.peakTitle')}</h3>
          <div style={{ width: '100%', height: 240, borderTop: '1px solid var(--border-hairline)', paddingTop: 12 }}>
            <ResponsiveContainer>
              <BarChart data={data.peak_hours}>
                <CartesianGrid strokeDasharray="2 3" stroke="var(--border-hairline)" vertical={false} />
                <XAxis dataKey="hour" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="loans" fill="#8C6B2F" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid-2 mb-6">
        <div>
          <h3 className="mb-3">{t('analytics.forecastTitle')}</h3>
          <div style={{ width: '100%', height: 240, borderTop: '1px solid var(--border-hairline)', paddingTop: 12 }}>
            <ResponsiveContainer>
              <AreaChart data={data.forecast}>
                <CartesianGrid strokeDasharray="2 3" stroke="var(--border-hairline)" vertical={false} />
                <XAxis dataKey="week" />
                <YAxis />
                <Tooltip />
                <Area type="monotone" dataKey="confidence_high" stroke="#8C6B2F" fill="#f3efe7" />
                <Area type="monotone" dataKey="predicted_loans" stroke="#183654" fill="rgba(24,54,84,0.12)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div>
          <h3 className="mb-3">{t('analytics.recsTitle')}</h3>
          {data.recommendations.length === 0 ? (
            <div className="text-muted text-sm">{t('common.empty')}</div>
          ) : (
            <div style={{ borderTop: '1px solid var(--border-ink)' }}>
              {data.recommendations.map((rec: any, i: number) => (
                <div key={i} style={{ padding: '12px 0', borderBottom: '1px solid var(--border-hairline)' }}>
                  <div className="mono text-xs" style={{ color: rec.type === 'TRANSFER' ? 'var(--sem-transit)' : 'var(--sem-held)', fontWeight: 600 }}>
                    {rec.type}
                  </div>
                  <div className="font-bold text-sm mt-1">{isEn ? rec.title_en : rec.title_vi}</div>
                  <div className="text-xs text-secondary mt-1">{isEn ? rec.reason_en : rec.reason_vi}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="grid-2">
        <div>
          <h3 className="mb-3">{t('analytics.formatTitle')}</h3>
          <div style={{ width: '100%', height: 220, borderTop: '1px solid var(--border-hairline)', paddingTop: 12 }}>
            <ResponsiveContainer>
              <BarChart data={data.format_comparison || []}>
                <CartesianGrid strokeDasharray="2 3" stroke="var(--border-hairline)" vertical={false} />
                <XAxis dataKey="format" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="titles" name={isEn ? 'Titles' : 'Đầu sách'} fill="#183654" radius={[2, 2, 0, 0]} />
                <Bar dataKey="active_loans" name={isEn ? 'Active Loans' : 'Đang mượn'} fill="#8C6B2F" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div>
          <h3 className="mb-3">{t('analytics.hotBooksTitle')}</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Category</th><th>Copies</th><th>Loans</th><th>Holds</th><th>Turnover</th></tr></thead>
              <tbody>
                {data.hot_books.map((b: any) => (
                  <tr key={b.id}>
                    <td className="font-bold">{b.title}</td>
                    <td className="cat-tag">{b.category}</td>
                    <td className="mono">{b.total_copies}</td>
                    <td className="mono">{b.loans}</td>
                    <td className="mono">{b.holds}</td>
                    <td className="mono">{b.turnover_rate}</td>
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
