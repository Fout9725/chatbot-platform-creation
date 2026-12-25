import { useQuery } from '@tanstack/react-query';
import { geoApi, GeoSourcesRow } from '@/lib/geo/api';
import Icon from '@/components/ui/icon';

function domainFavicon(domain: string): string {
  return `https://www.google.com/s2/favicons?domain=${domain}&sz=16`;
}

export default function SourcesFeed({ limit = 20 }: { limit?: number }) {
  const sourcesQ = useQuery({
    queryKey: ['geo-sources', limit],
    queryFn: () => geoApi.sources.list(30, limit),
  });

  const sources = sourcesQ.data?.sources || [];

  if (!sources.length && !sourcesQ.isLoading) {
    return (
      <div className="text-center py-8 bg-slate-50 border border-dashed rounded-xl">
        <Icon name="Link" size={28} className="text-slate-300 mx-auto mb-2" />
        <div className="text-sm text-slate-500">No sources captured yet</div>
      </div>
    );
  }

  return (
    <div className="space-y-2 max-h-[480px] overflow-y-auto pr-1">
      {sources.map((s) => (
        <div
          key={s.id}
          className="flex items-center gap-3 bg-white border rounded-lg p-2.5 hover:shadow-sm transition"
        >
          <img
            src={domainFavicon(s.domain)}
            alt=""
            className="w-5 h-5 rounded flex-shrink-0"
            onError={(e) => { (e.target as HTMLImageElement).style.display = 'none'; }}
          />
          <div className="flex-1 min-w-0">
            <a
              href={s.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm font-medium text-indigo-600 hover:text-indigo-800 truncate block"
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
  );
}
