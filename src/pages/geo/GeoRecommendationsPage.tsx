import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { geoApi, GeoRecommendation, GeoAnalysisReport } from '@/lib/geo/api';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

const SEVERITY_STYLE: Record<string, { icon: string; cls: string; label: string }> = {
  high: { icon: 'AlertTriangle', cls: 'bg-red-50 text-red-700 ring-red-200', label: 'Высокий' },
  medium: { icon: 'AlertCircle', cls: 'bg-amber-50 text-amber-700 ring-amber-200', label: 'Средний' },
  low: { icon: 'Info', cls: 'bg-slate-50 text-slate-600 ring-slate-200', label: 'Низкий' },
};

const CATEGORY_ICON: Record<string, string> = {
  content: 'FileText', brand: 'Building2', queries: 'Search',
  publications: 'Globe', monitoring: 'Radio', general: 'Settings',
};

const FILTERS = ['all', 'open', 'done', 'dismissed'] as const;

type Tab = 'recommendations' | 'report';

function MetricCard({ label, value, target, unit, good }: { label: string; value: number; target?: number; unit?: string; good?: boolean }) {
  const pct = target && target > 0 ? Math.min(100, Math.round(value / target * 100)) : 0;
  return (
    <div className="bg-white border rounded-xl p-4">
      <div className="text-xs text-slate-500 mb-1">{label}</div>
      <div className="text-2xl font-bold">{value}{unit || ''}</div>
      {target != null && (
        <div className="mt-2">
          <div className="flex items-center justify-between text-xs text-slate-500 mb-1">
            <span>Цель: {target}{unit || ''}</span>
            <span className={good !== undefined ? (good ? 'text-emerald-600' : 'text-amber-600') : ''}>{pct}%</span>
          </div>
          <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
            <div className={`h-full rounded-full transition-all ${pct >= 100 ? 'bg-emerald-500' : pct >= 50 ? 'bg-amber-400' : 'bg-red-400'}`} style={{ width: `${pct}%` }} />
          </div>
        </div>
      )}
    </div>
  );
}

export default function GeoRecommendationsPage() {
  const qc = useQueryClient();
  const [filter, setFilter] = useState<string>('open');
  const [tab, setTab] = useState<Tab>('recommendations');

  const recsQ = useQuery({
    queryKey: ['geo-recommendations'],
    queryFn: () => geoApi.recommendations.list(),
  });

  const reportQ = useQuery({
    queryKey: ['geo-analysis'],
    queryFn: () => geoApi.recommendations.analyze(),
    enabled: tab === 'report',
  });

  const updateRec = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => geoApi.recommendations.update(id, status),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['geo-recommendations'] });
      toast({ title: 'Статус обновлён' });
    },
  });

  const generateRec = useMutation({
    mutationFn: () => geoApi.recommendations.generate(),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['geo-recommendations'] });
      qc.invalidateQueries({ queryKey: ['geo-analysis'] });
      toast({ title: `Сгенерировано ${r.generated} новых рекомендаций` });
    },
  });

  const data = recsQ.data;
  const report = reportQ.data?.report;
  const allRecs = data?.recommendations || [];
  const filtered = filter === 'all' ? allRecs : allRecs.filter((r) => r.status === filter);
  const byCategory = data?.by_category || {};

  return (
    <div className="p-8 max-w-6xl mx-auto">
        <header className="flex items-start justify-between flex-wrap gap-4 mb-6">
          <div>
            <h1 className="text-3xl font-bold">Рекомендации</h1>
            <p className="text-slate-500 mt-1">Actionable шаги для улучшения AEO/GEO</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => generateRec.mutate()}
              disabled={generateRec.isPending}
              className="bg-indigo-600 text-white px-4 py-2 rounded-lg hover:bg-indigo-700 text-sm font-medium flex items-center gap-2"
            >
              <Icon name="Zap" size={16} />
              {generateRec.isPending ? 'Генерация…' : 'Сгенерировать'}
            </button>
          </div>
        </header>

        {/* Вкладки */}
        <div className="flex gap-1 mb-6 bg-slate-100 rounded-xl p-1 w-fit">
          <button
            onClick={() => setTab('recommendations')}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition ${tab === 'recommendations' ? 'bg-white shadow text-indigo-600' : 'text-slate-500 hover:text-slate-700'}`}
          >
            <Icon name="ListChecks" size={16} className="inline mr-1.5" />
            Рекомендации
            <span className="ml-2 text-xs bg-indigo-100 text-indigo-700 px-1.5 py-0.5 rounded-full">{data?.summary?.open || 0}</span>
          </button>
          <button
            onClick={() => setTab('report')}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition ${tab === 'report' ? 'bg-white shadow text-indigo-600' : 'text-slate-500 hover:text-slate-700'}`}
          >
            <Icon name="BarChart3" size={16} className="inline mr-1.5" />
            Анализ данных
          </button>
        </div>

        {tab === 'recommendations' && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3 mb-6">
              {Object.entries(byCategory).map(([cat, stats]) => (
                <div key={cat} className="bg-white border rounded-xl p-3">
                  <div className="flex items-center gap-2 mb-1">
                    <Icon name={CATEGORY_ICON[cat] || 'File'} size={14} className="text-slate-500" />
                    <span className="text-sm font-medium capitalize">{cat}</span>
                  </div>
                  <div className="text-2xl font-bold">{stats.open}</div>
                  <div className="text-xs text-slate-500">{stats.done} done / {stats.total} total</div>
                </div>
              ))}
            </div>

            <div className="flex items-center gap-2 mb-4">
              {FILTERS.map((f) => (
                <button
                  key={f}
                  onClick={() => setFilter(f)}
                  className={`px-3 py-1.5 text-sm rounded-lg font-medium transition ${
                    filter === f
                      ? 'bg-indigo-600 text-white shadow-md'
                      : 'bg-white border text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {f === 'all' ? 'Все' : f === 'open' ? 'Открытые' : f === 'done' ? 'Готово' : 'Отклонено'}
                </button>
              ))}
            </div>

            {recsQ.isLoading ? (
              <div className="text-center py-16 text-slate-400">Загрузка…</div>
            ) : filtered.length === 0 && (
              <div className="text-center py-16 bg-slate-50 border border-dashed rounded-xl">
                <Icon name="CheckCircle2" size={40} className="text-slate-300 mx-auto mb-3" />
                <div className="text-lg font-medium text-slate-600 mb-1">Нет рекомендаций</div>
                <p className="text-sm text-slate-400 mb-4">Нажмите «Сгенерировать» для анализа данных</p>
              </div>
            )}

            <div className="space-y-3">
              {filtered.map((r) => {
                const sev = SEVERITY_STYLE[r.severity] || SEVERITY_STYLE.medium;
                return (
                  <div key={r.id} className={`bg-white border rounded-xl p-4 hover:shadow-md transition ${r.status === 'done' ? 'opacity-60' : ''}`}>
                    <div className="flex items-start gap-3">
                      <div className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${sev.cls}`}>
                        <Icon name={sev.icon} size={18} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1 flex-wrap">
                          <span className="font-semibold">{r.title}</span>
                          <span className={`text-[11px] px-1.5 py-0.5 rounded-full font-medium ${sev.cls}`}>{sev.label}</span>
                          <span className="text-xs text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded-full">{r.category}</span>
                          <span className="text-xs text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded-full">{r.effort}</span>
                        </div>
                        <p className="text-sm text-slate-600 mb-1">{r.description}</p>
                        <div className="flex items-center gap-3 text-xs text-slate-500">
                          <span>Impact: {r.impact}</span>
                          {r.metric_name && r.metric_current != null && (
                            <span className="font-medium">Metric: {r.metric_current} / {r.metric_target}</span>
                          )}
                        </div>
                      </div>
                      <div className="flex gap-1 flex-shrink-0">
                        {r.status === 'open' && (
                          <>
                            <button onClick={() => updateRec.mutate({ id: r.id, status: 'done' })} className="p-2 rounded-lg hover:bg-emerald-50 text-emerald-600" title="Выполнено"><Icon name="CheckCircle" size={18} /></button>
                            <button onClick={() => updateRec.mutate({ id: r.id, status: 'dismissed' })} className="p-2 rounded-lg hover:bg-slate-100 text-slate-400" title="Отклонить"><Icon name="XCircle" size={18} /></button>
                          </>
                        )}
                        {r.status === 'done' && (
                          <button onClick={() => updateRec.mutate({ id: r.id, status: 'open' })} className="p-2 rounded-lg hover:bg-slate-100 text-slate-400" title="Открыть"><Icon name="RotateCcw" size={18} /></button>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </>
        )}

        {tab === 'report' && (
          <div className="space-y-6">
            {reportQ.isLoading ? (
              <div className="text-slate-500 py-8">Загрузка анализа…</div>
            ) : !report ? (
              <div className="text-center py-16 bg-slate-50 border border-dashed rounded-xl">
                <Icon name="BarChart3" size={40} className="text-slate-300 mx-auto mb-3" />
                <div className="text-lg font-medium text-slate-600 mb-1">Нет данных для анализа</div>
                <p className="text-sm text-slate-400">Запустите опрос, чтобы получить данные</p>
              </div>
            ) : (
              <ReportView report={report} />
            )}
          </div>
        )}
      </div>
  );
}

function ReportView({ report }: { report: GeoAnalysisReport }) {
  const sov = report.sov;
  const sent = report.sentiment;
  const cov = report.coverage;
  const pubs = report.publications;
  const content = report.content;
  const apik = report.api_keys;

  return (
    <>
      {/* Ключевые метрики */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <MetricCard label="SOV (доля голоса)" value={sov.own_sov_pct} target={50} unit="%" good={sov.own_sov_pct >= 50} />
        <MetricCard label="Покрытие запросов" value={cov.coverage_pct} target={70} unit="%" good={cov.coverage_pct >= 70} />
        <MetricCard label="Позитивный сентимент" value={sent.positive_pct} target={60} unit="%" good={sent.positive_pct >= 60} />
        <MetricCard label="Свежесть публикаций" value={pubs.avg_freshness} target={3} good={pubs.avg_freshness >= 3} />
      </div>

      {/* SOV по брендам */}
      <section className="bg-white border rounded-2xl p-6">
        <h2 className="font-semibold mb-4 flex items-center gap-2">
          <Icon name="PieChart" size={18} className="text-indigo-500" />
          Доля голоса (SOV) по брендам
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-slate-500">
                <th className="pb-2 font-medium">Бренд</th>
                <th className="pb-2 font-medium text-right">Упоминания</th>
                <th className="pb-2 font-medium text-right">SOV %</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(sov.brands)
                .sort(([, a], [, b]) => b.sov_pct - a.sov_pct)
                .map(([id, b]) => (
                  <tr key={id} className={`border-b last:border-0 ${b.is_own ? 'bg-indigo-50/50' : ''}`}>
                    <td className="py-2 flex items-center gap-2">
                      {b.is_own && <Icon name="Star" size={12} className="text-amber-500" />}
                      <span className={b.is_own ? 'font-medium' : ''}>{b.name}</span>
                      {b.is_own && <span className="text-[10px] text-indigo-500 bg-indigo-100 px-1 rounded">мой</span>}
                    </td>
                    <td className="py-2 text-right">{b.mentions}</td>
                    <td className="py-2 text-right font-medium">{b.sov_pct}%</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Сентимент */}
      <section className="bg-white border rounded-2xl p-6">
        <h2 className="font-semibold mb-4 flex items-center gap-2">
          <Icon name="Frown" size={18} className="text-slate-500" />
          Распределение тональности
        </h2>
        <div className="flex gap-4">
          {[
            { label: 'Позитив', value: sent.positive_pct, color: 'bg-emerald-500', text: 'text-emerald-600' },
            { label: 'Нейтрально', value: sent.neutral_pct, color: 'bg-slate-400', text: 'text-slate-600' },
            { label: 'Негатив', value: sent.negative_pct, color: 'bg-red-500', text: 'text-red-600' },
          ].map((s) => (
            <div key={s.label} className="flex-1 bg-slate-50 rounded-xl p-4 text-center">
              <div className={`text-2xl font-bold ${s.text}`}>{s.value}%</div>
              <div className="text-xs text-slate-500 mt-1">{s.label}</div>
              <div className="w-full h-2 bg-slate-200 rounded-full mt-2 overflow-hidden">
                <div className={`h-full rounded-full ${s.color}`} style={{ width: `${s.value}%` }} />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Источники цитирования */}
      {report.sources.top_domains.length > 0 && (
        <section className="bg-white border rounded-2xl p-6">
          <h2 className="font-semibold mb-4 flex items-center gap-2">
            <Icon name="Link" size={18} className="text-slate-500" />
            Топ источников (за неделю)
          </h2>
          <div className="flex flex-wrap gap-2">
            {report.sources.top_domains.map((s) => (
              <span key={s.domain} className="bg-slate-100 text-sm px-3 py-1.5 rounded-lg">
                {s.domain}
                <span className="ml-1.5 text-slate-500 font-medium">{s.count}</span>
              </span>
            ))}
          </div>
        </section>
      )}

      {/* Публикации и контент */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <section className="bg-white border rounded-2xl p-6">
          <h2 className="font-semibold mb-3 flex items-center gap-2">
            <Icon name="Send" size={18} className="text-purple-500" />
            Публикации
          </h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between"><span>Всего публикаций</span><b>{pubs.total}</b></div>
            <div className="flex justify-between"><span>Опубликовано за месяц</span><b>{pubs.published_last_month}</b></div>
            <div className="flex justify-between"><span>Средняя свежесть</span><b>{pubs.avg_freshness} / 5</b></div>
            <div className="flex justify-between"><span>Свежих (score ≥ 3)</span><b>{pubs.fresh_ok_count}</b></div>
          </div>
        </section>
        <section className="bg-white border rounded-2xl p-6">
          <h2 className="font-semibold mb-3 flex items-center gap-2">
            <Icon name="FileText" size={18} className="text-sky-500" />
            Контент
          </h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between"><span>Всего статей</span><b>{content.total_drafts}</b></div>
            <div className="flex justify-between"><span>Опубликовано</span><b>{content.published}</b></div>
          </div>
        </section>
      </div>

      {/* Внешние платформы */}
      <section className="bg-white border rounded-2xl p-6">
        <h2 className="font-semibold mb-3 flex items-center gap-2">
          <Icon name="Radio" size={18} className="text-slate-500" />
          Внешние платформы
        </h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className={`rounded-xl p-4 text-center border ${apik.reddit_configured ? 'bg-emerald-50 border-emerald-200' : 'bg-slate-50 border-slate-200'}`}>
            <Icon name="MessageCircle" size={24} className={apik.reddit_configured ? 'text-emerald-600' : 'text-slate-300'} />
            <div className="text-lg font-bold mt-1">{report.reddit.total}</div>
            <div className="text-xs text-slate-500">Reddit</div>
            {!apik.reddit_configured && <div className="text-[10px] text-amber-600 mt-1">не настроен</div>}
          </div>
          <div className={`rounded-xl p-4 text-center border ${apik.youtube_configured ? 'bg-emerald-50 border-emerald-200' : 'bg-slate-50 border-slate-200'}`}>
            <Icon name="Youtube" size={24} className={apik.youtube_configured ? 'text-red-500' : 'text-slate-300'} />
            <div className="text-lg font-bold mt-1">{report.platforms.youtube}</div>
            <div className="text-xs text-slate-500">YouTube</div>
            {!apik.youtube_configured && <div className="text-[10px] text-amber-600 mt-1">не настроен</div>}
          </div>
        </div>
      </section>
    </>
  );
}
