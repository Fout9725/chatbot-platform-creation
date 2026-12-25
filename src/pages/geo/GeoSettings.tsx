import { useState, useEffect, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import zxcvbn from 'zxcvbn';
import { geoApi } from '@/lib/geo/api';
import type { GeoModelOption } from '@/lib/geo/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

const POLL_PRESETS = [
  { h: 6, label: 'Каждые 6 часов' },
  { h: 12, label: 'Каждые 12 часов' },
  { h: 24, label: 'Раз в сутки' },
  { h: 48, label: 'Раз в 2 дня' },
  { h: 168, label: 'Раз в неделю' },
];

const PUB_PRESETS = [
  { h: 24, label: 'Ежедневно' },
  { h: 72, label: 'Раз в 3 дня' },
  { h: 168, label: 'Раз в неделю' },
  { h: 336, label: 'Раз в 2 недели' },
  { h: 720, label: 'Раз в месяц' },
];

const KIND_LABEL: Record<string, { label: string; icon: string; color: string }> = {
  poll: { label: 'Опрос LLM', icon: 'Zap', color: 'text-indigo-600' },
  pub_check: { label: 'Проверка публикаций', icon: 'ScanSearch', color: 'text-purple-600' },
};

const STATUS_BADGE: Record<string, string> = {
  ok: 'bg-emerald-100 text-emerald-700',
  running: 'bg-amber-100 text-amber-700',
  error: 'bg-rose-100 text-rose-700',
};

function formatDate(s: string | null) {
  if (!s) return '—';
  return new Date(s).toLocaleString('ru-RU', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function duration(start: string, end: string | null) {
  if (!end) return '…';
  const ms = new Date(end).getTime() - new Date(start).getTime();
  if (ms < 1000) return '<1 сек';
  if (ms < 60000) return `${Math.round(ms / 1000)} сек`;
  return `${Math.round(ms / 60000)} мин`;
}

function nextRunIn(last: string | null, intervalH: number, enabled: boolean) {
  if (!enabled) return 'Отключено';
  if (!last) return 'При следующем запуске CRON';
  const next = new Date(last).getTime() + intervalH * 3600_000;
  const diff = next - Date.now();
  if (diff <= 0) return 'Сейчас будет запущено';
  const h = Math.floor(diff / 3600_000);
  const m = Math.floor((diff % 3600_000) / 60_000);
  if (h > 24) return `Через ${Math.floor(h / 24)} дн ${h % 24} ч`;
  if (h > 0) return `Через ${h} ч ${m} мин`;
  return `Через ${m} мин`;
}

const MODEL_PROVIDER_LABEL: Record<string, string> = {
  openai_gpt4o: 'OpenAI (VseGPT)',
  yandex_gpt: 'YandexGPT',
};

export default function GeoSettings() {
  const qc = useQueryClient();
  const settingsQ = useQuery({ queryKey: ['geo-settings'], queryFn: () => geoApi.settings.get() });
  const runsQ = useQuery({ queryKey: ['geo-runs'], queryFn: () => geoApi.settings.runs(20) });

  const [pollEnabled, setPollEnabled] = useState(true);
  const [pollH, setPollH] = useState(24);
  const [pubEnabled, setPubEnabled] = useState(true);
  const [pubH, setPubH] = useState(168);
  const [company, setCompany] = useState('');
  const [pwCurrent, setPwCurrent] = useState('');
  const [pwNew, setPwNew] = useState('');
  const [pwConfirm, setPwConfirm] = useState('');

  const pwStrength = useMemo(() => {
    if (!pwNew) return null;
    return zxcvbn(pwNew);
  }, [pwNew]);

  const [redditClientId, setRedditClientId] = useState('');
  const [redditSecret, setRedditSecret] = useState('');
  const [youtubeKey, setYoutubeKey] = useState('');
  const [llmModel, setLlmModel] = useState('openai/gpt-4o-mini');

  useEffect(() => {
    const s = settingsQ.data?.settings;
    if (!s) return;
    setPollEnabled(s.poll_enabled);
    setPollH(s.poll_interval_hours);
    setPubEnabled(s.pub_check_enabled);
    setPubH(s.pub_check_interval_hours);
    setCompany(s.company);
    setRedditClientId(s.reddit_client_id || '');
    setRedditSecret(s.reddit_client_secret || '');
    setYoutubeKey(s.youtube_api_key || '');
    setLlmModel(s.poll_llm_model || 'openai/gpt-4o-mini');
  }, [settingsQ.data]);

  const pwMut = useMutation({
    mutationFn: (data: { current_password: string; new_password: string; new_password_confirm: string }) =>
      geoApi.auth.changePassword(data),
    onSuccess: () => {
      setPwCurrent('');
      setPwNew('');
      setPwConfirm('');
      toast({ title: 'Пароль изменён' });
    },
    onError: (e: Error) => {
      try {
        const err = JSON.parse(e.message);
        if (err.error === 'password_pwned') {
          toast({ title: 'Пароль скомпрометирован', description: `Найден в ${err.breach_count} утечках. Выберите другой пароль.`, variant: 'destructive' });
          return;
        }
      } catch {}
      toast({ title: 'Ошибка', description: e.message, variant: 'destructive' });
    },
  });

  const saveMut = useMutation({
    mutationFn: geoApi.settings.update,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['geo-settings'] });
      toast({ title: 'Настройки сохранены' });
    },
    onError: (e: Error) => toast({ title: 'Ошибка', description: e.message, variant: 'destructive' }),
  });

  const runNowMut = useMutation({
    mutationFn: () => geoApi.settings.runNow('all'),
    onSuccess: (r) => {
      toast({
        title: 'Запуск таймера запрошен',
        description: r.message || 'Опрос и проверка публикаций стартуют в течение минуты.',
      });
      qc.invalidateQueries({ queryKey: ['geo-settings'] });
      qc.invalidateQueries({ queryKey: ['geo-runs'] });
      qc.invalidateQueries({ queryKey: ['geo-overview'] });
    },
    onError: (e: Error) =>
      toast({ title: 'Не удалось запустить', description: e.message, variant: 'destructive' }),
  });

  const s = settingsQ.data?.settings;
  const runs = runsQ.data?.runs || [];
  const models: GeoModelOption[] = s?.available_models || [];

  return (
    <div className="p-8 max-w-5xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold">Настройки</h1>
        <p className="text-slate-500 mt-1">Расписание автоматических опросов, модель LLM и API-ключи</p>
      </div>

      {settingsQ.isLoading ? (
        <div className="text-slate-500">Загрузка…</div>
      ) : (
        <div className="space-y-6">
          <section className="bg-white border rounded-2xl p-6">
            <h2 className="font-semibold mb-4">Компания</h2>
            <div className="flex gap-3 items-end">
              <div className="flex-1">
                <Label htmlFor="company">Название</Label>
                <Input id="company" value={company} onChange={(e) => setCompany(e.target.value)} />
              </div>
              <div className="text-sm text-slate-500 pb-2">
                Тариф: <span className="font-medium">{s?.plan || '—'}</span>
              </div>
            </div>
            <Button
              size="sm"
              variant="outline"
              className="mt-3"
              onClick={() => saveMut.mutate({ company })}
              disabled={saveMut.isPending || company === s?.company}
            >
              <Icon name="Save" size={14} className="mr-1" />
              Сохранить название
            </Button>
          </section>

          <section className="bg-white border rounded-2xl p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h2 className="font-semibold flex items-center gap-2">
                  <Icon name="Zap" size={18} className="text-indigo-600" />
                  Авто-опрос LLM
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Запросы будут опрашиваться автоматически и попадать в дашборд
                </p>
              </div>
              <Switch checked={pollEnabled} onCheckedChange={setPollEnabled} />
            </div>
            <div className={pollEnabled ? '' : 'opacity-50 pointer-events-none'}>
              <Label className="mb-2 block">Частота</Label>
              <div className="flex flex-wrap gap-2">
                {POLL_PRESETS.map((p) => (
                  <button
                    key={p.h}
                    onClick={() => setPollH(p.h)}
                    className={`px-3 py-1.5 rounded-lg text-sm border transition ${
                      pollH === p.h ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white hover:bg-slate-50'
                    }`}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
              <div className="mt-4">
                <Label className="mb-2 block">Модель LLM для опроса</Label>
                <Select value={llmModel} onValueChange={setLlmModel}>
                  <SelectTrigger className="w-full max-w-sm">
                    <SelectValue placeholder="Выберите модель" />
                  </SelectTrigger>
                  <SelectContent>
                    {models.length === 0 ? (
                      <SelectItem value="openai/gpt-4o-mini">OpenAI GPT-4o Mini</SelectItem>
                    ) : (
                      models.map((m) => (
                        <SelectItem key={m.id} value={m.id}>
                          <span className="flex items-center gap-2">
                            <span className="text-xs text-slate-400">[{MODEL_PROVIDER_LABEL[m.provider] || m.provider}]</span>
                            {m.label}
                          </span>
                        </SelectItem>
                      ))
                    )}
                  </SelectContent>
                </Select>
                <p className="text-xs text-slate-400 mt-1">
                  Выбранная модель используется при опросе запросов. Доступность зависит от VseGPT.
                </p>
              </div>
              <div className="text-xs text-slate-500 mt-3 flex items-center gap-4 flex-wrap">
                <span>Последний запуск: {formatDate(s?.last_auto_poll_at || null)}</span>
                <span className="text-slate-400">·</span>
                <span>Следующий: {nextRunIn(s?.last_auto_poll_at || null, pollH, pollEnabled)}</span>
              </div>
            </div>
          </section>

          <section className="bg-white border rounded-2xl p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h2 className="font-semibold flex items-center gap-2">
                  <Icon name="ScanSearch" size={18} className="text-purple-600" />
                  Авто-проверка публикаций
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Опубликованные материалы будут проверяться на попадание в LLM-ответы
                </p>
              </div>
              <Switch checked={pubEnabled} onCheckedChange={setPubEnabled} />
            </div>
            <div className={pubEnabled ? '' : 'opacity-50 pointer-events-none'}>
              <Label className="mb-2 block">Частота</Label>
              <div className="flex flex-wrap gap-2">
                {PUB_PRESETS.map((p) => (
                  <button
                    key={p.h}
                    onClick={() => setPubH(p.h)}
                    className={`px-3 py-1.5 rounded-lg text-sm border transition ${
                      pubH === p.h ? 'bg-purple-600 text-white border-purple-600' : 'bg-white hover:bg-slate-50'
                    }`}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
              <div className="text-xs text-slate-500 mt-3 flex items-center gap-4 flex-wrap">
                <span>Последний запуск: {formatDate(s?.last_auto_pub_check_at || null)}</span>
                <span className="text-slate-400">·</span>
                <span>Следующий: {nextRunIn(s?.last_auto_pub_check_at || null, pubH, pubEnabled)}</span>
              </div>
            </div>
          </section>

          <div className="flex justify-end gap-3">
            <Button
              onClick={() =>
                saveMut.mutate({
                  poll_enabled: pollEnabled,
                  poll_interval_hours: pollH,
                  pub_check_enabled: pubEnabled,
                  pub_check_interval_hours: pubH,
                  poll_llm_model: llmModel,
                })
              }
              disabled={saveMut.isPending}
            >
              {saveMut.isPending ? (
                <><Icon name="Loader2" size={16} className="mr-2 animate-spin" />Сохранение…</>
              ) : (
                <><Icon name="Save" size={16} className="mr-2" />Сохранить расписание</>
              )}
            </Button>
          </div>

          <section className="bg-white border rounded-2xl p-6">
            <h2 className="font-semibold mb-4 flex items-center gap-2">
              <Icon name="Shield" size={18} className="text-emerald-600" />
              Безопасность
            </h2>
            <div className="space-y-3 max-w-sm">
              <div>
                <Label htmlFor="pw-current">Текущий пароль</Label>
                <Input id="pw-current" type="password" value={pwCurrent} onChange={(e) => setPwCurrent(e.target.value)} autoComplete="current-password" />
              </div>
              <div>
                <Label htmlFor="pw-new">Новый пароль</Label>
                <Input id="pw-new" type="password" value={pwNew} onChange={(e) => setPwNew(e.target.value)} autoComplete="new-password" />
                {pwStrength && (
                  <div className="mt-2">
                    <div className="flex gap-1 mb-1">
                      {[0, 1, 2, 3].map((i) => (
                        <div
                          key={i}
                          className={`h-1.5 flex-1 rounded-full transition-colors ${
                            i <= pwStrength.score
                              ? ['bg-red-500', 'bg-orange-500', 'bg-yellow-500', 'bg-lime-500', 'bg-emerald-500'][pwStrength.score]
                              : 'bg-slate-200'
                          }`}
                        />
                      ))}
                    </div>
                    <p className="text-xs text-slate-500">
                      {['Очень слабый', 'Слабый', 'Средний', 'Надёжный', 'Очень надёжный'][pwStrength.score]}
                      {pwStrength.feedback.warning && <span className="text-rose-500 ml-2">{pwStrength.feedback.warning}</span>}
                      {pwNew.length > 0 && pwNew.length < 8 && <span className="text-rose-500 ml-2">(минимум 8 символов)</span>}
                    </p>
                  </div>
                )}
              </div>
              <div>
                <Label htmlFor="pw-confirm">Подтверждение</Label>
                <Input id="pw-confirm" type="password" value={pwConfirm} onChange={(e) => setPwConfirm(e.target.value)} autoComplete="new-password" />
                {pwConfirm && pwNew !== pwConfirm && <p className="text-xs text-rose-500 mt-1">Пароли не совпадают</p>}
              </div>
              <Button
                size="sm"
                variant="outline"
                className="border-emerald-200 text-emerald-700 hover:bg-emerald-50"
                onClick={() => {
                  if (pwNew.length < 8) { toast({ title: 'Новый пароль должен быть минимум 8 символов', variant: 'destructive' }); return; }
                  if (pwNew !== pwConfirm) { toast({ title: 'Пароли не совпадают', variant: 'destructive' }); return; }
                  if (pwCurrent === pwNew) { toast({ title: 'Новый пароль совпадает с текущим', variant: 'destructive' }); return; }
                  pwMut.mutate({ current_password: pwCurrent, new_password: pwNew, new_password_confirm: pwConfirm });
                }}
                disabled={pwMut.isPending || !pwCurrent || !pwNew || !pwConfirm}
              >
                {pwMut.isPending ? (
                  <><Icon name="Loader2" size={14} className="mr-1 animate-spin" />Изменяю…</>
                ) : (
                  <><Icon name="Save" size={14} className="mr-1" />Сменить пароль</>
                )}
              </Button>
            </div>
          </section>

          <section className="bg-white border rounded-2xl p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h2 className="font-semibold flex items-center gap-2">
                  <Icon name="Key" size={18} className="text-amber-600" />
                  API-ключи внешних платформ
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Ключи хранятся в безопасности и используются только для вашего аккаунта
                </p>
              </div>
            </div>
            <div className="space-y-4 mb-4">
              <div>
                <Label htmlFor="reddit-id" className="flex items-center gap-1.5">
                  <Icon name="MessageCircle" size={14} className="text-orange-500" />
                  Reddit Client ID
                </Label>
                <Input
                  id="reddit-id"
                  value={redditClientId}
                  onChange={(e) => setRedditClientId(e.target.value)}
                  placeholder="начинается с App_"
                  className="mt-1"
                />
                <p className="text-xs text-slate-400 mt-1">
                  Создайте приложение Script на <a href="https://www.reddit.com/prefs/apps" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">reddit.com/prefs/apps</a>.
                  Redirect URI: <code>https://reddit.com</code>.
                  Подробнее: <a href="/geo/guide#api-keys" className="text-indigo-600 hover:underline">инструкция</a>
                </p>
              </div>
              <div>
                <Label htmlFor="reddit-secret" className="flex items-center gap-1.5">
                  <Icon name="Lock" size={14} className="text-orange-500" />
                  Reddit Client Secret
                </Label>
                <Input
                  id="reddit-secret"
                  type="password"
                  value={redditSecret}
                  onChange={(e) => setRedditSecret(e.target.value)}
                  placeholder="ваш Reddit Secret"
                  className="mt-1"
                />
              </div>
              <div>
                <Label htmlFor="youtube-key" className="flex items-center gap-1.5">
                  <Icon name="Youtube" size={14} className="text-red-500" />
                  YouTube Data API Key
                </Label>
                <Input
                  id="youtube-key"
                  type="password"
                  value={youtubeKey}
                  onChange={(e) => setYoutubeKey(e.target.value)}
                  placeholder="ваш YouTube API Key"
                  className="mt-1"
                />
                <p className="text-xs text-slate-400 mt-1">
                  Получите в <a href="https://console.cloud.google.com/apis/credentials" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Google Cloud Console</a>.
                </p>
              </div>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                saveMut.mutate({
                  reddit_client_id: redditClientId,
                  reddit_client_secret: redditSecret,
                  youtube_api_key: youtubeKey,
                })
              }
              disabled={saveMut.isPending}
            >
              <Icon name="Save" size={14} className="mr-1" />
              Сохранить API-ключи
            </Button>
          </section>

          <section className="bg-white border rounded-2xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-semibold flex items-center gap-2">
                <Icon name="History" size={18} />
                История запусков
              </h2>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  className="border-indigo-200 text-indigo-700 hover:bg-indigo-50"
                  disabled={runNowMut.isPending}
                  onClick={() => runNowMut.mutate()}
                >
                  {runNowMut.isPending ? (
                    <><Icon name="Loader2" size={14} className="mr-1 animate-spin" />Запускаю…</>
                  ) : (
                    <><Icon name="PlayCircle" size={14} className="mr-1" />Запустить сейчас</>
                  )}
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => qc.invalidateQueries({ queryKey: ['geo-runs'] })}
                >
                  <Icon name="RefreshCw" size={14} />
                </Button>
              </div>
            </div>
            {runsQ.isLoading ? (
              <div className="text-slate-400 text-sm">Загрузка…</div>
            ) : !runs.length ? (
              <div className="text-center py-8 text-sm text-slate-400">
                Запусков ещё не было. CRON стартует автоматически по расписанию.
              </div>
            ) : (
              <div className="divide-y -mx-2">
                {runs.map((r) => {
                  const k = KIND_LABEL[r.kind] || { label: r.kind, icon: 'Activity', color: 'text-slate-500' };
                  const stats = r.kind === 'poll'
                    ? `${r.polled} зап. · ${r.responses} отв. · ${r.mentions} упом.`
                    : `${r.checked} проверено · ${r.found} в LLM`;
                  return (
                    <div key={r.id} className="py-3 px-2 flex items-center gap-3 text-sm">
                      <Icon name={k.icon} size={16} className={k.color} />
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-medium">{k.label}</span>
                          <span className={`text-xs px-2 py-0.5 rounded-full ${STATUS_BADGE[r.status] || 'bg-slate-100'}`}>
                            {r.status === 'ok' ? 'Успех' : r.status === 'error' ? 'Ошибка' : 'Выполняется'}
                          </span>
                          <span className="text-xs text-slate-500">{stats}</span>
                        </div>
                        {r.error && <div className="text-xs text-rose-500 mt-0.5 truncate">{r.error}</div>}
                      </div>
                      <div className="text-xs text-slate-400 text-right">
                        <div>{formatDate(r.started_at)}</div>
                        <div>{duration(r.started_at, r.finished_at)}</div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
