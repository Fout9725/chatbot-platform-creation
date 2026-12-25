import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { geoApi, GeoTrackingResult } from '@/lib/geo/api';
import { Button } from '@/components/ui/button';
import Icon from '@/components/ui/icon';
import { Skeleton } from '@/components/ui/skeleton';
import { toast } from '@/hooks/use-toast';

const PLATFORM_ICONS: Record<string, string> = {
  chatgpt: 'Sparkles',
  perplexity: 'Search',
  gemini: 'Zap',
  claude: 'Brain',
  deepseek: 'Cpu',
};

const PLATFORM_LABELS: Record<string, string> = {
  chatgpt: 'ChatGPT',
  perplexity: 'Perplexity',
  gemini: 'Gemini',
  claude: 'Claude',
  deepseek: 'DeepSeek',
};

export default function GeoAITracking() {
  const qc = useQueryClient();
  const [running, setRunning] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['geo-tracking'],
    queryFn: () => geoApi.tracking.list(50),
  });

  const runMut = useMutation({
    mutationFn: () => geoApi.tracking.run(),
    onMutate: () => setRunning(true),
    onSettled: () => setRunning(false),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['geo-tracking'] });
      toast({ title: `Проверено: ${r.checked}`, description: `Упоминаний: ${r.mentioned}` });
    },
    onError: (e: Error) => toast({ title: 'Ошибка', description: e.message, variant: 'destructive' }),
  });

  const results: GeoTrackingResult[] = data?.results || [];
  const latestByPlatform: Record<string, GeoTrackingResult[]> = {};
  results.forEach((r) => {
    if (!latestByPlatform[r.ai_platform]) latestByPlatform[r.ai_platform] = [];
    if (latestByPlatform[r.ai_platform].length < 5) latestByPlatform[r.ai_platform].push(r);
  });

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="flex items-start justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold">AI-трекинг</h1>
          <p className="text-slate-500 mt-1">Как ваш бренд упоминается в ответах ChatGPT, Perplexity, Gemini и других AI</p>
        </div>
        <Button onClick={() => runMut.mutate()} disabled={running} className="bg-gradient-to-r from-indigo-600 to-purple-600 text-white">
          {running ? <><Icon name="Loader2" size={16} className="mr-2 animate-spin" />Проверяю…</> : <><Icon name="Sparkles" size={16} className="mr-2" />Проверить сейчас</>}
        </Button>
      </div>

      {isLoading ? (
        <div className="space-y-3"><Skeleton className="h-24 w-full rounded-xl" /><Skeleton className="h-24 w-full rounded-xl" /></div>
      ) : results.length === 0 ? (
        <div className="bg-white border rounded-2xl p-12 text-center">
          <Icon name="Sparkles" size={48} className="text-indigo-300 mx-auto mb-4" />
          <h2 className="text-lg font-semibold mb-2">Пока нет данных</h2>
          <p className="text-slate-500 mb-4">Нажмите «Проверить сейчас» чтобы узнать, как AI-платформы упоминают ваш бренд</p>
          <Button onClick={() => runMut.mutate()} disabled={running}>
            <Icon name="Sparkles" size={16} className="mr-2" />Проверить сейчас
          </Button>
        </div>
      ) : (
        <div className="space-y-6">
          {Object.entries(latestByPlatform).map(([platform, items]) => (
            <div key={platform} className="bg-white border rounded-2xl overflow-hidden">
              <div className="bg-gradient-to-r from-indigo-50 to-purple-50 px-6 py-3 border-b flex items-center gap-3">
                <Icon name={PLATFORM_ICONS[platform] || 'Globe'} size={18} className="text-indigo-600" />
                <span className="font-semibold">{PLATFORM_LABELS[platform] || platform}</span>
                <span className="text-xs text-slate-500 ml-auto">{items.length} проверок</span>
              </div>
              <div className="divide-y">
                {items.map((r) => (
                  <div key={r.id} className="px-6 py-3 hover:bg-slate-50">
                    <div className="flex items-start gap-3">
                      <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5 ${
                        r.mentioned ? 'bg-emerald-100 text-emerald-600' : 'bg-rose-100 text-rose-500'
                      }`}>
                        <Icon name={r.mentioned ? 'CheckCircle' : 'XCircle'} size={16} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-sm font-medium">{r.brand_name}</span>
                          {r.sentiment && (
                            <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${
                              r.sentiment === 'positive' ? 'bg-emerald-100 text-emerald-700' :
                              r.sentiment === 'negative' ? 'bg-rose-100 text-rose-700' : 'bg-slate-100 text-slate-600'
                            }`}>
                              {r.sentiment === 'positive' ? '👍' : r.sentiment === 'negative' ? '👎' : '➖'}
                            </span>
                          )}
                        </div>
                        {r.snippet && (
                          <div className="text-xs text-slate-600 line-clamp-2 mb-1">{r.snippet}</div>
                        )}
                        {r.response_text && (
                          <div className="mt-1">
                            <button
                              onClick={() => setExpandedId(expandedId === r.id ? null : r.id)}
                              className="text-[10px] text-indigo-500 hover:text-indigo-700 flex items-center gap-1"
                            >
                              <Icon name={expandedId === r.id ? 'ChevronUp' : 'ChevronDown'} size={10} />
                              {expandedId === r.id ? 'Скрыть ответ' : 'Полный ответ AI'}
                            </button>
                            {expandedId === r.id && (
                              <div className="mt-2 p-4 bg-white border rounded-xl text-sm text-slate-700 whitespace-pre-wrap leading-relaxed">
                                <div className="text-[10px] text-slate-400 mb-2">Вопрос: {r.query_text}</div>
                                <div className="border-t pt-2">{r.response_text}</div>
                              </div>
                            )}
                          </div>
                        )}
                        <div className="text-[10px] text-slate-400">
                          {new Date(r.created_at).toLocaleString('ru-RU')}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
