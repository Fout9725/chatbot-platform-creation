import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useGeoAuth } from '@/contexts/GeoAuthContext';
import { geoApi } from '@/lib/geo/api';
import StatCard from '@/components/geo/StatCard';
import SovChart from '@/components/geo/SovChart';
import SovBars from '@/components/geo/SovBars';
import MentionsFeed from '@/components/geo/MentionsFeed';
import CoverageTable from '@/components/geo/CoverageTable';
import AutoPollStatus from '@/components/geo/AutoPollStatus';
import RecommendationsPanel from '@/components/geo/RecommendationsPanel';
import SourcesFeed from '@/components/geo/SourcesFeed';
import PubCheckStatsPanel from '@/components/geo/PubCheckStatsPanel';
import ReportDialog from '@/components/geo/ReportDialog';
import GeoReferralBanner from '@/components/geo/GeoReferralBanner';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

const PERIODS = [
  { d: 1, label: '24ч' },
  { d: 7, label: '7д' },
  { d: 30, label: '30д' },
];

export default function GeoDashboard() {
  const { user } = useGeoAuth();
  const qc = useQueryClient();
  const [days, setDays] = useState(7);
  const [sovBrandsOpen, setSovBrandsOpen] = useState(false);
  const [openMentions, setOpenMentions] = useState(false);
  const [openCoverage, setOpenCoverage] = useState(false);
  const [openRecs, setOpenRecs] = useState(false);
  const [openSources, setOpenSources] = useState(false);

  const overviewQ = useQuery({
    queryKey: ['geo-overview', days],
    queryFn: () => geoApi.analytics.overview(days),
  });

  const trendQ = useQuery({
    queryKey: ['geo-trend', days],
    queryFn: () => geoApi.analytics.sovTrend(days),
  });

  const mentionsQ = useQuery({
    queryKey: ['geo-mentions', days],
    queryFn: () => geoApi.analytics.mentions(days, 15),
  });

  const coverageQ = useQuery({
    queryKey: ['geo-coverage', days],
    queryFn: () => geoApi.analytics.coverage(days),
  });

  const [pollProgress, setPollProgress] = useState<{ processed: number; total: number } | null>(null);
  const [reportOpen, setReportOpen] = useState(false);

  const pollAll = useMutation({
    mutationFn: () =>
      geoApi.pollAll((info) => setPollProgress({ processed: info.processed, total: info.total })),
    onMutate: () => setPollProgress({ processed: 0, total: 0 }),
    onSettled: () => setPollProgress(null),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['geo-overview'] });
      qc.invalidateQueries({ queryKey: ['geo-trend'] });
      qc.invalidateQueries({ queryKey: ['geo-mentions'] });
      qc.invalidateQueries({ queryKey: ['geo-coverage'] });
      qc.invalidateQueries({ queryKey: ['geo-queries'] });
      const errCount = r.errors?.length || 0;
      const isEmpty = r.note === 'no_active_queries' || (r.polled === 0 && errCount === 0);
      if (r.note === 'billing_blocked') {
        toast({
          title: 'У поставщика моделей нет средств',
          description:
            'Опрос остановлен: у поставщика моделей закончились средства или превышен лимит. Пополните баланс или подождите автосброса лимита. Связь: @Fou9725',
          variant: 'destructive',
        });
        return;
      }
      toast({
        title: isEmpty
          ? 'Нет активных запросов'
          : errCount > 0
            ? `Опрос завершён с ${errCount} ошибками`
            : 'Опрос завершён',
        description: `Опрошено: ${r.polled}, ответов: ${r.responses}, упоминаний: ${r.mentions}${
          errCount > 0 ? ` · ошибок: ${errCount}` : ''
        }`,
        variant: errCount > 0 && r.polled === 0 ? 'destructive' : 'default',
      });
    },
    onError: (e: Error) =>
      toast({
        title: 'Ошибка опроса',
        description:
          e.message ||
          'Не удалось завершить опрос. Попробуйте через минуту или опросите запросы по одному в разделе «Запросы».',
        variant: 'destructive',
      }),
  });

  const settingsQ = useQuery({
    queryKey: ['geo-settings'],
    queryFn: () => geoApi.settings.get(),
    staleTime: 60000,
  });
  const s = settingsQ.data?.settings;
  const missingReddit = s && !s.reddit_client_id;
  const missingYoutube = s && !s.youtube_api_key;

  const o = overviewQ.data;
  const isEmpty = o && o.queries.total === 0;

  return (
    <div className="p-8 max-w-7xl mx-auto">
      {(missingReddit || missingYoutube) && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 mb-6 flex items-start gap-3">
          <Icon name="AlertTriangle" size={18} className="text-amber-600 mt-0.5 flex-shrink-0" />
          <div className="text-sm text-amber-800">
            <b className="block mb-0.5">Не настроены API-ключи</b>
            {missingReddit && <span>Reddit · </span>}
            {missingYoutube && <span>YouTube · </span>}
            <span>Мониторинг внешних платформ не работает.</span>{' '}
            <a href="/geo/settings" className="text-indigo-600 hover:underline font-medium">Настроить ключи →</a>
          </div>
        </div>
      )}

      <GeoReferralBanner />

      <header className="flex items-start justify-between flex-wrap gap-4 mb-8">
        <div>
          <h1 className="text-3xl font-bold">Дашборд</h1>
          <p className="text-slate-500 mt-1">Привет, {user?.company}! Вот срез по упоминаниям бренда.</p>
          <div className="flex items-center gap-2 mt-1">
            <span className="text-xs text-slate-400">Тариф:</span>
            <span className={`text-xs font-medium px-2 py-0.5 rounded ${
              s?.plan === 'trial' ? 'bg-yellow-100 text-yellow-800' :
              s?.plan === 'basic' ? 'bg-blue-100 text-blue-800' :
              s?.plan === 'pro' ? 'bg-purple-100 text-purple-800' :
              s?.plan === 'enterprise' ? 'bg-green-100 text-green-800' : 'bg-gray-100'
            }`}>
              {s?.plan_label || s?.plan || 'Free'}
            </span>
            {s && <Link to="/geo/pricing" className="text-xs text-indigo-600 hover:underline">Сменить тариф →</Link>}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <div className="bg-white border rounded-lg p-1 flex">
            {PERIODS.map((p) => (
              <button
                key={p.d}
                onClick={() => setDays(p.d)}
                className={`px-3 py-1.5 text-sm rounded-md transition font-medium ${
                  days === p.d
                    ? 'bg-gradient-to-r from-indigo-500 to-purple-600 text-white shadow-md shadow-indigo-500/30'
                    : 'text-slate-600 hover:bg-slate-50'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          <Button onClick={() => pollAll.mutate()} disabled={pollAll.isPending}>
            {pollAll.isPending ? (
              <>
                <Icon name="Loader2" size={16} className="mr-2 animate-spin" />
                {pollProgress && pollProgress.total > 0
                  ? `Опрос ${Number(pollProgress.processed)}/${Number(pollProgress.total)}…`
                  : 'Опрос…'}
              </>
            ) : (
              <>
                <Icon name="Zap" size={16} className="mr-2" />
                Опросить все
              </>
            )}
          </Button>
          <Button variant="outline" onClick={() => setReportOpen(true)}>
            <Icon name="Download" size={16} className="mr-2" />
            Скачать отчёт
          </Button>
        </div>
      </header>

      <div className="mb-6">
        <AutoPollStatus />
      </div>

      {isEmpty && (
        <div className="bg-indigo-50 border border-indigo-200 rounded-2xl p-6 mb-6 flex items-start gap-4">
          <Icon name="Rocket" size={28} className="text-indigo-600 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <h3 className="font-semibold mb-1">Начните за 5 шагов</h3>
            <p className="text-sm text-slate-600 mb-3">
              Добавьте бренды, заведите запросы и запустите первый опрос — данные появятся сразу.
              Не уверены, с чего начать? Откройте подробный гайд — там пошаговые инструкции,
              чек-лист AEO и план на 90 дней.
            </p>
            <div className="flex gap-2 flex-wrap">
              <a href="/geo/guide" className="text-sm bg-indigo-600 text-white px-3 py-1.5 rounded-lg hover:bg-indigo-700">
                📖 Открыть гайд
              </a>
              <a href="/geo/brands" className="text-sm bg-white border px-3 py-1.5 rounded-lg hover:bg-slate-50">
                → Добавить бренды
              </a>
              <a href="/geo/queries" className="text-sm bg-white border px-3 py-1.5 rounded-lg hover:bg-slate-50">
                → Добавить запросы
              </a>
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <StatCard
          label="Видимость в AI"
          value={o?.mention_rate != null ? `${o.mention_rate}%` : '—'}
          hint={
            o?.mention_rate != null
              ? `В ${o.responses_with_mention} из ${o.responses} ответов · всего упоминаний: ${o.mentions}`
              : 'AI-ответы с упоминанием бренда'
          }
          icon="Eye"
          color="indigo"
          progress={o?.mention_rate}
          progressLabel={
            o?.mention_rate != null
              ? o.competitors_count > 0
                ? `SOV ${o.own_sov}% · конкурентов: ${o.competitors_count}`
                : 'Добавьте конкурентов в бренды для SOV'
              : undefined
          }
        />
        <StatCard
          label="Упоминаний бренда"
          value={o?.mentions != null ? o.mentions : '—'}
          hint={
            o?.mentions != null
              ? `≈ ${(o.mentions / Math.max(1, days)).toFixed(1)} в день за ${days} дн`
              : `за ${days} дн`
          }
          icon="Quote"
          color="emerald"
        />
        <StatCard
          label="Покрыто запросов"
          value={
            o?.covered_queries != null && o?.queries?.active != null ? `${o.covered_queries} / ${o.queries.active}` : '—'
          }
          hint="Где LLM назвали ваш бренд"
          icon="Target"
          color="amber"
          progress={
            o?.queries?.active
              ? (o.covered_queries / o.queries.active) * 100
              : undefined
          }
          progressLabel={
            o?.queries?.active
              ? `${o.covered_queries} из ${o.queries.active} запросов`
              : undefined
          }
        />
        <StatCard
          label="Ответов LLM"
          value={o?.responses != null ? o.responses : '—'}
          hint={
            o?.queries?.active
              ? `≈ ${((o.responses ?? 0) / Math.max(1, o.queries.active)).toFixed(1)} ответа на запрос`
              : `за ${days} дн`
          }
          icon="MessageSquare"
          color="purple"
        />
      </div>

      <div className="bg-white border rounded-2xl p-4 mb-6">
        <div className="flex items-center justify-between mb-2">
          <h2 className="font-semibold text-sm">SOV</h2>
          <button onClick={() => setSovBrandsOpen(!sovBrandsOpen)} className="text-xs text-indigo-600 hover:text-indigo-800 flex items-center gap-1">
            <Icon name={sovBrandsOpen ? 'ChevronUp' : 'ChevronDown'} size={14} />
            {sovBrandsOpen ? 'Скрыть бренды' : 'Бренды'}
          </button>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className={sovBrandsOpen ? 'lg:col-span-2' : 'lg:col-span-3'}>
            {trendQ.isLoading ? (
              <Skeleton className="h-48 w-full rounded-xl" />
            ) : trendQ.isError ? (
              <div className="h-48 flex items-center justify-center text-rose-500 text-sm">Ошибка загрузки графика</div>
            ) : (
              <SovChart trend={trendQ.data?.trend || []} brands={trendQ.data?.brands || []} height="h-48" />
            )}
          </div>
          {sovBrandsOpen && (
            <div>
              <h3 className="font-medium text-xs text-slate-500 mb-1">По брендам</h3>
              {overviewQ.isLoading ? (
                <Skeleton className="h-40 w-full rounded-xl" />
              ) : overviewQ.isError ? (
                <div className="text-rose-500 text-sm">Ошибка загрузки</div>
              ) : (
                <SovBars sov={o?.sov || []} />
              )}
            </div>
          )}
        </div>
      </div>

      <PubCheckStatsPanel />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-6">
        <div className="bg-white border rounded-2xl p-4">
          <button onClick={() => setOpenMentions(!openMentions)} className="w-full flex items-center justify-between mb-2">
            <h2 className="font-semibold text-sm">Последние упоминания</h2>
            <Icon name={openMentions ? 'ChevronUp' : 'ChevronDown'} size={16} className="text-slate-400" />
          </button>
          {openMentions && (
            mentionsQ.isLoading ? (
              <Skeleton className="h-64 w-full rounded-xl" />
            ) : mentionsQ.isError ? (
              <div className="text-rose-500 text-sm">Ошибка загрузки</div>
            ) : (
              <MentionsFeed mentions={mentionsQ.data?.mentions || []} />
            )
          )}
        </div>
        <div className="bg-white border rounded-2xl p-4">
          <button onClick={() => setOpenCoverage(!openCoverage)} className="w-full flex items-center justify-between mb-2">
            <h2 className="font-semibold text-sm">Покрытие запросов</h2>
            <Icon name={openCoverage ? 'ChevronUp' : 'ChevronDown'} size={16} className="text-slate-400" />
          </button>
          {openCoverage && (
            coverageQ.isLoading ? (
              <Skeleton className="h-64 w-full rounded-xl" />
            ) : coverageQ.isError ? (
              <div className="text-rose-500 text-sm">Ошибка загрузки</div>
            ) : (
              <CoverageTable rows={coverageQ.data?.coverage || []} />
            )
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-4">
        <div className="bg-white border rounded-2xl p-4">
          <button onClick={() => setOpenRecs(!openRecs)} className="w-full flex items-center justify-between mb-2">
            <h2 className="font-semibold text-sm">Рекомендации</h2>
            <Icon name={openRecs ? 'ChevronUp' : 'ChevronDown'} size={16} className="text-slate-400" />
          </button>
          {openRecs && <RecommendationsPanel />}
        </div>
        <div className="bg-white border rounded-2xl p-4">
          <button onClick={() => setOpenSources(!openSources)} className="w-full flex items-center justify-between mb-2">
            <h2 className="font-semibold text-sm">Источники цитирования AI</h2>
            <Icon name={openSources ? 'ChevronUp' : 'ChevronDown'} size={16} className="text-slate-400" />
          </button>
          {openSources && <SourcesFeed limit={20} />}
        </div>
      </div>
      <ReportDialog open={reportOpen} onClose={() => setReportOpen(false)} />
    </div>
  );
}