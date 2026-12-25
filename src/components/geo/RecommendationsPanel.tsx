import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { geoApi, GeoRecommendation } from '@/lib/geo/api';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

const SEVERITY: Record<string, { icon: string; cls: string; label: string }> = {
  high: { icon: 'AlertTriangle', cls: 'bg-red-50 text-red-700 border-red-200', label: 'High' },
  medium: { icon: 'AlertCircle', cls: 'bg-amber-50 text-amber-700 border-amber-200', label: 'Medium' },
  low: { icon: 'Info', cls: 'bg-slate-50 text-slate-600 border-slate-200', label: 'Low' },
};

const CATEGORY_LABEL: Record<string, string> = {
  content: 'Content',
  brand: 'Brand',
  queries: 'Queries',
  publications: 'Publications',
  general: 'General',
};

export default function RecommendationsPanel() {
  const qc = useQueryClient();

  const recsQ = useQuery({
    queryKey: ['geo-recommendations'],
    queryFn: () => geoApi.recommendations.list(),
  });

  const updateRec = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      geoApi.recommendations.update(id, status),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['geo-recommendations'] });
      toast({ title: 'Recommendation updated' });
    },
  });

  const generateRec = useMutation({
    mutationFn: () => geoApi.recommendations.generate(),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['geo-recommendations'] });
      toast({ title: `Generated ${r.generated} new recommendations` });
    },
  });

  const data = recsQ.data;
  const recs = data?.recommendations || [];
  const summary = data?.summary || { open: 0, done: 0, dismissed: 0 };

  if (!recs.length && !recsQ.isLoading) {
    return (
      <div className="text-center py-8 bg-slate-50 border border-dashed rounded-xl">
        <Icon name="ListChecks" size={32} className="text-slate-300 mx-auto mb-2" />
        <div className="text-sm text-slate-500 mb-3">No recommendations yet</div>
        <button
          onClick={() => generateRec.mutate()}
          className="text-sm bg-indigo-600 text-white px-3 py-1.5 rounded-lg hover:bg-indigo-700"
        >
          Generate from data
        </button>
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <div className="flex gap-2 text-xs">
          <span className="bg-red-50 text-red-700 px-2 py-0.5 rounded-full font-medium">
            {summary.open} open
          </span>
          <span className="bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full font-medium">
            {summary.done} done
          </span>
          <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">
            {summary.dismissed} dismissed
          </span>
        </div>
        <button
          onClick={() => generateRec.mutate()}
          disabled={generateRec.isPending}
          className="text-xs text-indigo-600 hover:text-indigo-800 font-medium"
        >
          {generateRec.isPending ? 'Generating…' : 'Regenerate'}
        </button>
      </div>

      <div className="space-y-2 max-h-[480px] overflow-y-auto pr-1">
        {recs.map((r) => {
          const sev = SEVERITY[r.severity] || SEVERITY.medium;
          return (
            <div
              key={r.id}
              className={`border rounded-xl p-3 transition hover:shadow-sm ${
                r.status === 'done' ? 'opacity-50' : ''
              } ${sev.cls}`}
            >
              <div className="flex items-start gap-2">
                <Icon name={sev.icon} size={14} className="mt-0.5 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-1.5 mb-0.5 flex-wrap">
                    <span className="font-semibold text-sm">{r.title}</span>
                    <span className="text-[10px] uppercase bg-white/80 px-1.5 py-0.5 rounded font-medium">
                      {CATEGORY_LABEL[r.category] || r.category}
                    </span>
                    <span className="text-[10px] uppercase bg-white/80 px-1.5 py-0.5 rounded font-medium">
                      {r.effort}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 mb-1">{r.description}</p>
                  <div className="flex items-center gap-2 text-[11px] text-slate-500">
                    <span>{r.impact}</span>
                    {r.metric_name && r.metric_current != null && (
                      <span className="font-medium">
                        {r.metric_current}/{r.metric_target}
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex gap-1 flex-shrink-0">
                  {r.status === 'open' && (
                    <>
                      <button
                        onClick={() => updateRec.mutate({ id: r.id, status: 'done' })}
                        className="p-1 rounded hover:bg-emerald-100 text-emerald-600"
                        title="Mark done"
                      >
                        <Icon name="Check" size={14} />
                      </button>
                      <button
                        onClick={() => updateRec.mutate({ id: r.id, status: 'dismissed' })}
                        className="p-1 rounded hover:bg-slate-200 text-slate-400"
                        title="Dismiss"
                      >
                        <Icon name="X" size={14} />
                      </button>
                    </>
                  )}
                  {r.status === 'done' && (
                    <button
                      onClick={() => updateRec.mutate({ id: r.id, status: 'open' })}
                      className="p-1 rounded hover:bg-slate-100 text-slate-400"
                      title="Reopen"
                    >
                      <Icon name="RotateCcw" size={14} />
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
