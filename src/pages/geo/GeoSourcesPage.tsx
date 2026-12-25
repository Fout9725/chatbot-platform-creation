import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { geoApi, GeoSourcesRow } from '@/lib/geo/api';
import Icon from '@/components/ui/icon';

function domainFavicon(domain: string): string {
  return `https://www.google.com/s2/favicons?domain=${domain}&sz=32`;
}

const PERIODS = [
  { d: 7, label: '7д' },
  { d: 30, label: '30д' },
  { d: 90, label: '90д' },
];

export default function GeoSourcesPage() {
  const [days, setDays] = useState(30);
  const [limit] = useState(100);

  const sourcesQ = useQuery({
    queryKey: ['geo-sources', days, limit],
    queryFn: () => geoApi.sources.list(days, limit),
  });

  const data = sourcesQ.data;

  const domains = new Map<string, { count: number; sources: GeoSourcesRow[] }>();
  (data?.sources || []).forEach((s) => {
    if (!domains.has(s.domain)) domains.set(s.domain, { count: 0, sources: [] });
    const entry = domains.get(s.domain)!;
    entry.count += 1;
    entry.sources.push(s);
  });
  const sortedDomains = [...domains.entries()].sort((a, b) => b[1].count - a[1].count);

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <header className="flex items-start justify-between flex-wrap gap-4 mb-6">
        <div>
          <h1 className="text-3xl font-bold">Источники цитирования</h1>
          <p className="text-slate-500 mt-1">
            Домены, на которые ссылаются AI-модели в ответах на ваши запросы
          </p>
        </div>
        <div className="bg-white border rounded-lg p-1 flex">
          {PERIODS.map((p) => (
            <button
              key={p.d}
              onClick={() => setDays(p.d)}
              className={`px-3 py-1.5 text-sm rounded-md transition font-medium ${
                days === p.d
                  ? 'bg-gradient-to-r from-indigo-500 to-purple-600 text-white shadow-md'
                  : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </header>

      {sourcesQ.isLoading ? (
        <div className="text-center py-16 text-slate-400">Загрузка…</div>
      ) : !data?.sources?.length ? (
        <div className="text-center py-16 bg-slate-50 border border-dashed rounded-xl">
          <Icon name="Link" size={40} className="text-slate-300 mx-auto mb-3" />
          <div className="text-lg font-medium text-slate-600 mb-1">Нет источников</div>
          <p className="text-sm text-slate-400">Запустите опрос запросов — здесь появятся источники</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
            <div className="bg-white border rounded-xl p-3">
              <div className="text-2xl font-bold">{data.total}</div>
              <div className="text-xs text-slate-500">Всего источников</div>
            </div>
            <div className="bg-white border rounded-xl p-3">
              <div className="text-2xl font-bold">{sortedDomains.length}</div>
              <div className="text-xs text-slate-500">Уникальных доменов</div>
            </div>
            <div className="bg-white border rounded-xl p-3">
              <div className="text-2xl font-bold">
                {sortedDomains.filter(([, v]) => v.count >= 5).length}
              </div>
              <div className="text-xs text-slate-500">Часто цитируемых (5+)</div>
            </div>
            <div className="bg-white border rounded-xl p-3">
              <div className="text-2xl font-bold">
                {sortedDomains.filter(([, v]) => v.count === 1).length}
              </div>
              <div className="text-xs text-slate-500">Разовых ссылок</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* List grouped by domain */}
            <div className="bg-white border rounded-2xl p-6">
              <h2 className="font-semibold mb-4">По доменам</h2>
              <div className="space-y-2 max-h-[600px] overflow-y-auto pr-1">
                {sortedDomains.map(([domain, info]) => (
                  <div key={domain} className="flex items-center gap-3 p-2 rounded-lg hover:bg-slate-50">
                    <img
                      src={domainFavicon(domain)}
                      alt=""
                      className="w-6 h-6 rounded"
                      onError={(e) => { (e.target as HTMLImageElement).style.display = 'none'; }}
                    />
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium truncate">{domain}</div>
                      <div className="text-xs text-slate-500">{info.count} references</div>
                    </div>
                    <a
                      href={`https://${domain}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-indigo-500 hover:text-indigo-700"
                    >
                      <Icon name="ExternalLink" size={14} />
                    </a>
                  </div>
                ))}
              </div>
            </div>

            {/* Recent sources feed */}
            <div className="bg-white border rounded-2xl p-6">
              <h2 className="font-semibold mb-4">Последние ссылки</h2>
              <div className="space-y-2 max-h-[600px] overflow-y-auto pr-1">
                {(data?.sources || []).slice(0, 50).map((s) => (
                  <div key={s.id} className="flex items-start gap-2 p-2 rounded-lg hover:bg-slate-50">
                    <img
                      src={domainFavicon(s.domain)}
                      alt=""
                      className="w-4 h-4 rounded mt-1"
                      onError={(e) => { (e.target as HTMLImageElement).style.display = 'none'; }}
                    />
                    <div className="flex-1 min-w-0">
                      <a
                        href={s.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm text-indigo-600 hover:text-indigo-800 truncate block"
                      >
                        {s.title || s.url}
                      </a>
                      <div className="flex items-center gap-2 text-[11px] text-slate-500">
                        <span>{s.domain}</span>
                        <span className="bg-slate-100 px-1.5 py-0.5 rounded">{s.provider}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
