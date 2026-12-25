import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { geoApi } from '@/lib/geo/api';
import { Skeleton } from '@/components/ui/skeleton';
import Icon from '@/components/ui/icon';

const PROVIDER_LABELS: Record<string, string> = {
  url_alive: 'Страница жива (HTTP)',
  duckduckgo: 'DuckDuckGo / Bing',
  yandex_search: 'Яндекс (поиск)',
  perplexity: 'Perplexity (AI)',
  perplexity_sonar: 'Perplexity Sonar',
};

function pct(v: number | null | undefined, total?: number, found?: number): string {
  if (v != null && !isNaN(v)) return `${Math.round(v)}%`;
  if (total != null && found != null && total > 0) return `${Math.round((found / total) * 100)}%`;
  return '—';
}

function cls(v: number | null | undefined): string {
  if (v == null || isNaN(v)) return 'text-slate-400';
  return v >= 50 ? 'text-emerald-600' : v >= 20 ? 'text-amber-600' : 'text-red-600';
}

function fmt(v: number | null | undefined, fallback = '—'): string {
  return v != null ? String(v) : fallback;
}

function daysAgo(ageDays: number): string {
  if (ageDays < 1) return 'сегодня';
  if (ageDays < 2) return 'вчера';
  if (ageDays < 7) return `${Math.round(ageDays)} дн. назад`;
  if (ageDays < 30) return `${Math.round(ageDays / 7)} нед. назад`;
  if (ageDays < 365) return `${Math.round(ageDays / 30)} мес. назад`;
  return `${Math.round(ageDays / 365)} лет назад`;
}

function barW(part: number, total: number): string {
  return `${Math.max(4, (part / Math.max(1, total)) * 100)}%`;
}

export default function PubCheckStatsPanel() {
  const [openFreshness, setOpenFreshness] = useState(false);
  const [openSentiment, setOpenSentiment] = useState(false);
  const [openChecks, setOpenChecks] = useState(false);
  const [openStaleList, setOpenStaleList] = useState(false);

  const { data, isLoading, isError } = useQuery({
    queryKey: ['geo-pub-check-stats'],
    queryFn: () => geoApi.analytics.pubCheckStats(),
  });

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
        <Skeleton className="h-40 rounded-2xl" />
        <Skeleton className="h-40 rounded-2xl" />
        <Skeleton className="h-48 rounded-2xl lg:col-span-2" />
      </div>
    );
  }

  if (isError || !data) return null;

  const { freshness, check_stats, sentiment, stale_publications } = data;

  const providers = Object.entries(check_stats);
  if (!freshness.total && !sentiment.total && providers.length === 0) return null;

  const entries = Object.entries(PROVIDER_LABELS).filter(([k]) => k in check_stats);
  const otherEntries = providers.filter(([k]) => !(k in PROVIDER_LABELS));

  const dist = freshness.distribution;
  const showStaleWarning = freshness.stale_count > 0;
  const hasDist = dist && (dist.w1 > 0 || dist.w2 > 0 || dist.w3 > 0);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
      <div className="bg-white border rounded-2xl p-4">
        <button onClick={() => setOpenFreshness(!openFreshness)} className="w-full flex items-center justify-between mb-2">
          <h2 className="font-semibold text-sm flex items-center gap-2">
            <Icon name="Clock" size={16} className="text-purple-500" />
            Свежесть публикаций
          </h2>
          <Icon name={openFreshness ? 'ChevronUp' : 'ChevronDown'} size={16} className="text-slate-400" />
        </button>
        {openFreshness && (
          <>
            <div className="flex items-baseline gap-2 mb-1">
              <span className="text-3xl font-bold">{freshness.avg_score?.toFixed(1) ?? '—'}</span>
              <span className="text-slate-400">/ 5</span>
              {freshness.avg_score != null && (
                freshness.avg_score >= 3
                  ? <span className="text-xs bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full ml-2">Хорошо</span>
                  : <span className="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full ml-2">Нужно обновить</span>
              )}
            </div>
            <div className="text-sm text-slate-500 mb-3">Порог: ≥ 3.0</div>
            <div className="flex gap-4 text-sm mb-3">
              <div className="flex items-center gap-1">
                <span className="text-emerald-600 font-medium text-lg">{freshness.good_count ?? 0}</span>
                <span className="text-slate-500">свежих</span>
              </div>
              <div className="flex items-center gap-1">
                <span className="text-amber-600 font-medium text-lg">{freshness.stale_count ?? 0}</span>
                <span className="text-slate-500">устарело</span>
              </div>
              <div className="flex items-center gap-1">
                <span className="text-slate-600 font-medium text-lg">{freshness.total ?? 0}</span>
                <span className="text-slate-500">всего</span>
              </div>
            </div>

            {hasDist && (
              <div className="mb-3">
                <div className="flex items-center gap-1 text-xs text-slate-400 mb-1">
                  {[
                    { key: 'w1', label: '<7д', cls: 'bg-emerald-400' },
                    { key: 'w2', label: '7–14д', cls: 'bg-emerald-300' },
                    { key: 'w3', label: '14–21д', cls: 'bg-amber-300' },
                    { key: 'm2', label: '21–45д', cls: 'bg-orange-400' },
                    { key: 'old', label: '>45д', cls: 'bg-red-400' },
                  ].map((b) => (
                    dist[b.key] > 0 && (
                      <div key={b.key} className="flex items-center gap-1">
                        <span className={`inline-block w-2 h-2 rounded ${b.cls}`} />
                        <span>{b.label}: {dist[b.key]}</span>
                      </div>
                    )
                  ))}
                </div>
                <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden flex">
                  {[
                    { key: 'w1', cls: 'bg-emerald-400' },
                    { key: 'w2', cls: 'bg-emerald-300' },
                    { key: 'w3', cls: 'bg-amber-300' },
                    { key: 'm2', cls: 'bg-orange-400' },
                    { key: 'old', cls: 'bg-red-400' },
                  ].map((b) =>
                    dist[b.key] > 0 && (
                      <div key={b.key} className={`h-full ${b.cls}`} style={{ width: barW(dist[b.key], freshness.total) }} />
                    )
                  )}
                </div>
              </div>
            )}

            <div className="text-xs text-slate-400 leading-relaxed bg-slate-50 rounded-lg p-2.5 mb-3">
              <b>Как считается:</b> первые 21 день — 5.0→3.0, 22–45 дн. — 3.0→0.0, после 45 дн. — 0.0.
              Средний балл снижают старые публикации — обновите их, чтобы поднять score.
            </div>

            {showStaleWarning && (
              <div className="mb-3 bg-amber-50 border border-amber-200 rounded-xl p-3">
                <div className="flex items-start gap-2">
                  <Icon name="AlertTriangle" size={16} className="text-amber-600 mt-0.5 flex-shrink-0" />
                  <div className="text-xs text-amber-800">
                    <span className="font-medium">{freshness.stale_count} публикаций </span>
                    устарело (балл ниже 3.0).
                    <a href="/geo/content" className="block mt-1 text-amber-700 underline font-medium">Перейти в Контент →</a>
                  </div>
                </div>
              </div>
            )}

            {stale_publications.length > 0 && (
              <div>
                <button onClick={() => setOpenStaleList(!openStaleList)} className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700 mb-1">
                  <Icon name={openStaleList ? 'ChevronDown' : 'ChevronRight'} size={12} />
                  {openStaleList ? 'Скрыть список' : `Показать слабые публикации (${stale_publications.length})`}
                </button>
                {openStaleList && (
                  <div className="max-h-48 overflow-y-auto space-y-1">
                    {stale_publications.map((p) => (
                      <div key={p.id} className="flex items-center justify-between bg-slate-50 rounded-lg px-3 py-1.5 text-xs">
                        <div className="flex-1 min-w-0 mr-2">
                          <div className="truncate font-medium text-slate-700">{p.title || 'Без названия'}</div>
                          <div className="text-slate-400">{daysAgo(p.age_days)}</div>
                        </div>
                        <span className={`flex-shrink-0 font-medium ${
                          p.freshness_score >= 1 ? 'text-amber-600' : 'text-red-600'
                        }`}>
                          {p.freshness_score.toFixed(1)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>

      <div className="bg-white border rounded-2xl p-4">
        <button onClick={() => setOpenSentiment(!openSentiment)} className="w-full flex items-center justify-between mb-2">
          <h2 className="font-semibold text-sm flex items-center gap-2">
            <Icon name="Frown" size={16} className="text-slate-500" />
            Тональность (Sentiment)
          </h2>
          <Icon name={openSentiment ? 'ChevronUp' : 'ChevronDown'} size={16} className="text-slate-400" />
        </button>
        {openSentiment && (
          sentiment.total > 0 ? (
            <>
              <div className="flex gap-4">
                {[
                  { label: 'Позитив', value: sentiment.positive, pct: Math.round((sentiment.positive / sentiment.total) * 100), color: 'bg-emerald-500', text: 'text-emerald-600' },
                  { label: 'Нейтрально', value: sentiment.neutral, pct: Math.round((sentiment.neutral / sentiment.total) * 100), color: 'bg-slate-400', text: 'text-slate-600' },
                  { label: 'Негатив', value: sentiment.negative, pct: Math.round((sentiment.negative / sentiment.total) * 100), color: 'bg-red-500', text: 'text-red-600' },
                ].map((s) => (
                  <div key={s.label} className="flex-1 bg-slate-50 rounded-xl p-4 text-center">
                    <div className={`text-2xl font-bold ${s.text}`}>{s.pct}%</div>
                    <div className="text-xs text-slate-500 mt-1">{s.label}</div>
                    <div className="w-full h-2 bg-slate-200 rounded-full mt-2 overflow-hidden">
                      <div className={`h-full rounded-full ${s.color}`} style={{ width: `${s.pct}%` }} />
                    </div>
                    <div className="text-xs text-slate-400 mt-1">{s.value}</div>
                  </div>
                ))}
              </div>
              <div className="text-xs text-slate-400 mt-2 text-center">
                Средний score: {sentiment.avg_score?.toFixed(2) ?? '—'}
                {sentiment.avg_score != null && (
                  sentiment.avg_score > 0.2 ? ' — позитивная' : sentiment.avg_score < -0.2 ? ' — негативная' : ' — нейтральная'
                )}
              </div>
            </>
          ) : (
            <div className="text-sm text-slate-400 py-4 text-center">Нет данных</div>
          )
        )}
      </div>

      <div className="bg-white border rounded-2xl p-4 lg:col-span-2">
        <button onClick={() => setOpenChecks(!openChecks)} className="w-full flex items-center justify-between mb-2">
          <h2 className="font-semibold text-sm flex items-center gap-2">
            <Icon name="ScanSearch" size={16} className="text-indigo-500" />
            Проверки публикаций
          </h2>
          <Icon name={openChecks ? 'ChevronUp' : 'ChevronDown'} size={16} className="text-slate-400" />
        </button>
        {openChecks && (
          providers.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-slate-500">
                    <th className="pb-2 font-medium">Провайдер</th>
                    <th className="pb-2 font-medium text-right">Всего</th>
                    <th className="pb-2 font-medium text-right">Найдено</th>
                    <th className="pb-2 font-medium text-right">%</th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map(([provider, stats]) => (
                    <tr key={provider} className="border-b last:border-0">
                      <td className="py-2">{PROVIDER_LABELS[provider]}</td>
                      <td className="py-2 text-right text-slate-600">{fmt(stats.total)}</td>
                      <td className="py-2 text-right">{fmt(stats.found)}</td>
                      <td className="py-2 text-right font-medium">
                        <span className={cls(stats.found_rate)}>
                          {pct(stats.found_rate, stats.total, stats.found)}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {otherEntries.map(([provider, stats]) => (
                    <tr key={provider} className="border-b last:border-0 text-slate-500">
                      <td className="py-2">{provider}</td>
                      <td className="py-2 text-right">{fmt(stats.total)}</td>
                      <td className="py-2 text-right">{fmt(stats.found)}</td>
                      <td className="py-2 text-right">{pct(stats.found_rate, stats.total, stats.found)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="text-sm text-slate-400 py-4 text-center">Нет данных</div>
          )
        )}
      </div>
    </div>
  );
}
