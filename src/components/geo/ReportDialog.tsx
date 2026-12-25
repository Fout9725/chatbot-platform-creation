import { useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { geoApi } from '@/lib/geo/api';
import { useGeoProject } from '@/contexts/GeoProjectContext';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import Icon from '@/components/ui/icon';

interface ReportDialogProps {
  open: boolean;
  onClose: () => void;
}

export default function ReportDialog({ open, onClose }: ReportDialogProps) {
  const { current } = useGeoProject();
  const [days, setDays] = useState(30);
  const reportRef = useRef<HTMLDivElement>(null);

  const overviewQ = useQuery({
    queryKey: ['geo-overview', days],
    queryFn: () => geoApi.analytics.overview(days),
    enabled: open,
  });
  const trendQ = useQuery({
    queryKey: ['geo-trend', days],
    queryFn: () => geoApi.analytics.sovTrend(days),
    enabled: open,
  });
  const mentionsQ = useQuery({
    queryKey: ['geo-mentions', days],
    queryFn: () => geoApi.analytics.mentions(days, 20),
    enabled: open,
  });
  const coverageQ = useQuery({
    queryKey: ['geo-coverage', days],
    queryFn: () => geoApi.analytics.coverage(days),
    enabled: open,
  });

  const o = overviewQ.data;
  const trend = trendQ.data;
  const mentions = mentionsQ.data?.mentions || [];
  const coverage = coverageQ.data?.coverage || [];

  const handlePrint = () => {
    const win = window.open('', '_blank', 'width=900,height=700');
    if (!win || !reportRef.current) return;
    win.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>GEO Factory — Отчёт</title>
      <style>
        body { font-family: -apple-system, sans-serif; padding: 40px; color: #1e293b; line-height: 1.6; }
        h1 { font-size: 24px; margin-bottom: 4px; }
        h2 { font-size: 16px; color: #64748b; margin: 24px 0 8px; border-bottom: 2px solid #e2e8f0; padding-bottom: 4px; }
        .meta { color: #94a3b8; font-size: 13px; margin-bottom: 20px; }
        table { width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 13px; }
        th { background: #f1f5f9; text-align: left; padding: 6px 10px; font-weight: 600; }
        td { padding: 6px 10px; border-bottom: 1px solid #f1f5f9; }
        .stat-row { display: flex; gap: 20px; margin: 16px 0; }
        .stat-box { flex: 1; background: #f8fafc; border-radius: 12px; padding: 16px; text-align: center; }
        .stat-value { font-size: 28px; font-weight: 700; }
        .stat-label { font-size: 12px; color: #64748b; }
        .sent-pos { color: #059669; } .sent-neg { color: #dc2626; } .sent-neu { color: #64748b; }
        .bar { height: 8px; background: #e2e8f0; border-radius: 4px; margin: 4px 0; }
        .bar-fill { height: 8px; background: #6366f1; border-radius: 4px; }
        @media print { body { padding: 20px; } }
      </style></head><body>
      ${reportRef.current.innerHTML}
      </body></html>`);
    win.document.close();
    setTimeout(() => win.print(), 500);
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Icon name="FileText" size={20} />
            Отчёт GEO Factory
            <span className="text-sm font-normal text-slate-400 ml-auto">
              <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="border rounded px-2 py-0.5 text-xs">
                <option value={7}>7 дней</option>
                <option value={30}>30 дней</option>
                <option value={90}>90 дней</option>
              </select>
            </span>
          </DialogTitle>
        </DialogHeader>

        <div ref={reportRef} className="p-6">
          <div className="text-center border-b pb-4 mb-4">
            <h1 className="text-2xl font-bold">{current?.name || 'Проект'}</h1>
            <p className="text-sm text-slate-500">Отчёт GEO Factory за {days} дн · {new Date().toLocaleDateString('ru-RU')}</p>
          </div>

          <div className="stat-row">
            <div className="stat-box">
              <div className="stat-value text-indigo-600">{o?.own_sov ?? '—'}%</div>
              <div className="stat-label">Доля голоса (SOV)</div>
            </div>
            <div className="stat-box">
              <div className="stat-value text-emerald-600">{o?.mentions ?? '—'}</div>
              <div className="stat-label">Упоминаний бренда</div>
            </div>
            <div className="stat-box">
              <div className="stat-value text-amber-600">{o?.covered_queries ?? '—'}/{o?.queries?.active ?? '—'}</div>
              <div className="stat-label">Покрыто запросов</div>
            </div>
            <div className="stat-box">
              <div className="stat-value text-purple-600">{o?.responses ?? '—'}</div>
              <div className="stat-label">Ответов LLM</div>
            </div>
          </div>

          {o?.sov && o.sov.length > 0 && (
            <>
              <h2>SOV по брендам</h2>
              <table>
                <thead><tr><th>Бренд</th><th>Упоминаний</th><th>SOV</th><th>Тональность</th></tr></thead>
                <tbody>
                  {o.sov.map((b: any) => (
                    <tr key={b.brand_id}>
                      <td><b>{b.name}</b>{b.is_own ? ' (мой)' : ''}</td>
                      <td>{b.mentions}</td>
                      <td>
                        <div className="bar"><div className="bar-fill" style={{ width: `${b.sov}%` }} /></div>
                        {b.sov}%
                      </td>
                      <td className={b.avg_sentiment > 0.2 ? 'sent-pos' : b.avg_sentiment < -0.2 ? 'sent-neg' : 'sent-neu'}>
                        {b.avg_sentiment > 0.2 ? '👍' : b.avg_sentiment < -0.2 ? '👎' : '➖'} {b.avg_sentiment?.toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {trend?.trend && trend.trend.length > 0 && (
            <>
              <h2>Динамика SOV</h2>
              <table>
                <thead><tr><th>Дата</th><th>Всего</th>{trend.brands?.map((b: any) => <th key={b.id}>{b.name}</th>)}</tr></thead>
                <tbody>
                  {trend.trend.map((p: any, i: number) => (
                    <tr key={i}>
                      <td>{p.day}</td>
                      <td>{p.total}</td>
                      {trend.brands?.map((b: any) => <td key={b.id}>{p[b.name]}%</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {mentions.length > 0 && (
            <>
              <h2>Последние упоминания</h2>
              <table>
                <thead><tr><th>Бренд</th><th>Тональность</th><th>Сниппет</th><th>Провайдер</th></tr></thead>
                <tbody>
                  {mentions.slice(0, 10).map((m: any, i: number) => (
                    <tr key={i}>
                      <td><b>{m.brand_name}</b></td>
                      <td className={m.sentiment === 'positive' ? 'sent-pos' : m.sentiment === 'negative' ? 'sent-neg' : 'sent-neu'}>
                        {m.sentiment}
                      </td>
                      <td style={{ maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{m.snippet}</td>
                      <td>{m.provider}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {coverage.length > 0 && (
            <>
              <h2>Покрытие запросов</h2>
              <table>
                <thead><tr><th>Запрос</th><th>Ответов</th><th>Свои</th><th>Конкуренты</th></tr></thead>
                <tbody>
                  {coverage.slice(0, 10).map((c: any, i: number) => (
                    <tr key={i}>
                      <td>{c.text}</td>
                      <td>{c.responses}</td>
                      <td>{c.own_mentions}</td>
                      <td>{c.competitor_mentions}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          <div className="text-center text-xs text-slate-400 mt-8 pt-4 border-t">
            Сгенерировано GEO Factory · {new Date().toISOString().slice(0, 10)}
          </div>
        </div>

        <div className="flex justify-end gap-2 mt-4">
          <Button variant="outline" onClick={onClose}>Закрыть</Button>
          <Button onClick={handlePrint}>
            <Icon name="Download" size={16} className="mr-2" />
            Скачать PDF
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
