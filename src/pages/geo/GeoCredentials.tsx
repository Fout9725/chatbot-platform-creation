import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { geoApi } from '@/lib/geo/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

export default function GeoCredentials() {
  const qc = useQueryClient();
  const settingsQ = useQuery({ queryKey: ['geo-settings'], queryFn: () => geoApi.settings.get() });

  const [redditId, setRedditId] = useState('');
  const [redditSecret, setRedditSecret] = useState('');
  const [youtubeKey, setYoutubeKey] = useState('');

  useEffect(() => {
    const s = settingsQ.data?.settings;
    if (!s) return;
    setRedditId(s.reddit_client_id || '');
    setRedditSecret(s.reddit_client_secret || '');
    setYoutubeKey(s.youtube_api_key || '');
  }, [settingsQ.data]);

  const hasReddit = !!(redditId && redditSecret);
  const hasYoutube = !!youtubeKey;

  const saveMut = useMutation({
    mutationFn: geoApi.settings.update,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['geo-settings'] });
      toast({ title: 'API-ключи сохранены' });
    },
    onError: (e: Error) => toast({ title: 'Ошибка', description: e.message, variant: 'destructive' }),
  });

  return (
    <div className="p-8 max-w-3xl mx-auto">
        <div className="mb-8">
          <h1 className="text-3xl font-bold flex items-center gap-3">
            <Icon name="Key" size={28} className="text-amber-500" />
            API-ключи
          </h1>
          <p className="text-slate-500 mt-1">
            Ключи для внешних платформ хранятся в безопасности и используются только для вашего аккаунта
          </p>
        </div>

        {!hasReddit && !hasYoutube && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 mb-6 text-sm flex items-start gap-3">
            <Icon name="AlertTriangle" size={18} className="text-amber-600 mt-0.5 flex-shrink-0" />
            <div>
              <b className="text-amber-800">API-ключи не настроены</b>
              <p className="text-amber-700 mt-1">
                Без ключей мониторинг Reddit и YouTube недоступен. Введите ключи ниже, чтобы
                расширить источники данных и получать более полную аналитику.
              </p>
            </div>
          </div>
        )}

        <div className="space-y-6">
          <section className="bg-white border rounded-2xl p-6">
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-center gap-3">
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${hasReddit ? 'bg-emerald-50 text-emerald-600' : 'bg-slate-100 text-slate-400'}`}>
                  <Icon name={hasReddit ? 'CheckCircle' : 'MessageCircle'} size={20} />
                </div>
                <div>
                  <h2 className="font-semibold">Reddit API</h2>
                  <p className="text-xs text-slate-500">
                    {hasReddit ? 'Ключи настроены' : 'Не настроены — мониторинг Reddit не работает'}
                  </p>
                </div>
              </div>
            </div>
            <div className="space-y-4">
              <div>
                <Label htmlFor="cred-reddit-id">Client ID</Label>
                <Input
                  id="cred-reddit-id"
                  value={redditId}
                  onChange={(e) => setRedditId(e.target.value)}
                  placeholder="ваш Reddit Client ID"
                  className="mt-1"
                />
                <p className="text-xs text-slate-400 mt-1">
                  Создайте приложение на{' '}
                  <a href="https://www.reddit.com/prefs/apps" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">
                    reddit.com/prefs/apps
                  </a>
                </p>
              </div>
              <div>
                <Label htmlFor="cred-reddit-secret">Client Secret</Label>
                <Input
                  id="cred-reddit-secret"
                  type="password"
                  value={redditSecret}
                  onChange={(e) => setRedditSecret(e.target.value)}
                  placeholder="ваш Reddit Secret"
                  className="mt-1 font-mono text-xs"
                />
              </div>
            </div>
          </section>

          <section className="bg-white border rounded-2xl p-6">
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-center gap-3">
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${hasYoutube ? 'bg-emerald-50 text-emerald-600' : 'bg-slate-100 text-slate-400'}`}>
                  <Icon name={hasYoutube ? 'CheckCircle' : 'Youtube'} size={20} />
                </div>
                <div>
                  <h2 className="font-semibold">YouTube Data API</h2>
                  <p className="text-xs text-slate-500">
                    {hasYoutube ? 'Ключ настроен' : 'Не настроен — мониторинг YouTube не работает'}
                  </p>
                </div>
              </div>
            </div>
            <div>
              <Label htmlFor="cred-youtube-key">API Key</Label>
              <Input
                id="cred-youtube-key"
                type="password"
                value={youtubeKey}
                onChange={(e) => setYoutubeKey(e.target.value)}
                placeholder="ваш YouTube API Key"
                className="mt-1 font-mono text-xs"
              />
              <p className="text-xs text-slate-400 mt-1">
                Получите в{' '}
                <a href="https://console.cloud.google.com/apis/credentials" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">
                  Google Cloud Console
                </a>
              </p>
            </div>
          </section>

          <div className="flex justify-end">
            <Button
              onClick={() =>
                saveMut.mutate({
                  reddit_client_id: redditId,
                  reddit_client_secret: redditSecret,
                  youtube_api_key: youtubeKey,
                })
              }
              disabled={saveMut.isPending}
              size="lg"
              className="px-8"
            >
              {saveMut.isPending ? (
                <><Icon name="Loader2" size={18} className="mr-2 animate-spin" />Сохранение…</>
              ) : (
                <><Icon name="Save" size={18} className="mr-2" />Сохранить ключи</>
              )}
            </Button>
          </div>

          <section className="bg-white border rounded-2xl p-6">
            <h2 className="font-semibold mb-3">Инструкция по получению ключей</h2>
            <div className="space-y-4 text-sm text-slate-600">
              <div>
                <h3 className="font-medium text-slate-900 mb-1">Reddit</h3>
                <ol className="list-decimal pl-5 space-y-1">
                  <li><b>Для коммерческого использования API требуется явное письменное разрешение Reddit.</b> Платформа — коммерческий продукт для мониторинга брендов. Подайте заявку через <a href="https://support.reddithelp.com/hc/en-us/requests/new?ticket_form_id=14868593862164&amp;tf_42139884615700=api_request_type_enterprise_clone" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">форму Enterprise-доступа</a> и получите подтверждение, прежде чем использовать API.</li>
                  <li>Ознакомьтесь с <a href="https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Responsible Builder Policy</a>, <a href="https://redditinc.com/policies/developer-terms" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Developer Terms</a> и <a href="https://redditinc.com/policies/data-api-terms" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Data API Terms</a> — использование API регулируется этими документами.</li>
                  <li>Зайдите на <a href="https://www.reddit.com/prefs/apps" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">reddit.com/prefs/apps</a> (нужен аккаунт Reddit). Нажмите «Create App», выберите тип <b>Script</b> (personal use script).</li>
                  <li>Заполните <b>name</b> (например «GEO Monitor — [название бренда]»), <b>description</b> и <b>about url</b> — укажите реальное назначение приложения (требование прозрачности).</li>
                  <li>В поле <b>redirect uri</b> укажите <code>https://reddit.com</code> (обязательное поле; для Script-приложений не используется).</li>
                  <li>После создания скопируйте <b>Client ID</b> (строка под названием приложения) и <b>Secret</b> (рядом с пометкой «secret»).</li>
                  <li>Введите их в поля выше и нажмите «Сохранить ключи».</li>
                </ol>
                <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs">
                  <b>Обратите внимание.</b> Платформа использует ваши ключи для <b>чтения публичных данных</b>
                  (посты, комментарии, метаданные) через Reddit API на серверной стороне в рамках
                  вашего проекта мониторинга бренда. Данные не передаются третьим лицам, не используются
                  для обучения ML/AI-моделей. Платформа не публикует, не голосует и не манипулирует
                  контентом Reddit. Соблюдайте лимиты API (не более 60 запросов в минуту на приложение).
                  Нарушение политики Reddit может привести к отзыву токенов и блокировке приложения.
                </div>
              </div>
              <div>
                <h3 className="font-medium text-slate-900 mb-1">YouTube</h3>
                <ol className="list-decimal pl-5 space-y-1">
                  <li>Зайдите в <a href="https://console.cloud.google.com/apis/credentials" target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">Google Cloud Console</a>.</li>
                  <li>Создайте проект, включите <b>YouTube Data API v3</b> (библиотека API → YouTube Data API v3 → Enable).</li>
                  <li>Перейдите в <b>Credentials</b> → <b>Create Credentials</b> → <b>API Key</b>.</li>
                  <li>Скопируйте ключ и введите его в поле выше. Нажмите «Сохранить ключи».</li>
                  <li>Рекомендуется ограничить ключ: в настройках ключа выберите <b>API restrictions</b> → <b>YouTube Data API v3</b>.</li>
                </ol>
              </div>
            </div>
          </section>
        </div>
      </div>
  );
}
