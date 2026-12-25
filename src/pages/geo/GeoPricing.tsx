import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useGeoAuth } from '@/contexts/GeoAuthContext';
import { geoApi, GeoPlanDetail } from '@/lib/geo/api';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

const PLANS_META: Record<string, { icon: string; color: string; popular?: boolean }> = {
  trial: { icon: 'Rocket', color: 'from-yellow-500 to-orange-500' },
  basic: { icon: 'Zap', color: 'from-blue-500 to-cyan-500' },
  pro: { icon: 'Crown', color: 'from-purple-500 to-pink-500', popular: true },
  enterprise: { icon: 'Building2', color: 'from-green-500 to-emerald-500' },
};

const FEATURE_ICONS: Record<string, string> = {
  projects: 'FolderTree',
  queries_per_poll: 'Search',
  polls_per_month: 'RefreshCw',
  min_interval_hours: 'Clock',
  brands_per_project: 'Tag',
  regions: 'Globe',
  sources: 'Database',
  history_days: 'Calendar',
  team_members: 'Users',
  reports: 'FileText',
  api_access: 'Code2',
  support: 'Headphones',
};

function formatLimit(val: number, unit: string): string {
  if (val === -1) return `∞ ${unit}`;
  return `${val} ${unit}`;
}

function formatPrice(price: number): string {
  if (price === 0) return 'Бесплатно';
  return `${price.toLocaleString('ru-RU')} ₽`;
}

export default function GeoPricing() {
  const { user } = useGeoAuth();
  const navigate = useNavigate();
  const [yearly, setYearly] = useState(false);
  const [plans, setPlans] = useState<Record<string, GeoPlanDetail> | null>(null);

  useEffect(() => {
    geoApi.settings.get().then(r => {
      setPlans(null);
    }).catch(() => {});
  }, []);

  const planIds = ['trial', 'basic', 'pro', 'enterprise'];
  const meta = PLANS_META;

  return (
      <div className="min-h-screen bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 text-white">
        <div className="container mx-auto px-4 py-12">
          <div className="text-center mb-12">
            <h1 className="text-4xl font-bold mb-4">Тарифы GEO Factory</h1>
            <p className="text-xl text-gray-300 max-w-3xl mx-auto">
              Мониторинг позиций бренда в поисковых системах. Выберите тариф под свои задачи.
            </p>
            {user?.plan && user.plan !== 'trial' && (
              <Badge className="mt-4 bg-green-600 text-white text-sm px-4 py-1">
                Текущий тариф: {user.plan}
              </Badge>
            )}
          </div>

          <div className="flex items-center justify-center gap-3 mb-10">
            <Label htmlFor="yearly" className={`cursor-pointer ${!yearly ? 'text-white font-semibold' : 'text-gray-400'}`}>
              Ежемесячно
            </Label>
            <Switch id="yearly" checked={yearly} onCheckedChange={setYearly} />
            <Label htmlFor="yearly" className={`cursor-pointer ${yearly ? 'text-white font-semibold' : 'text-gray-400'}`}>
              Ежегодно
              <Badge className="ml-2 bg-green-600 text-xs">−17%</Badge>
            </Label>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6 max-w-7xl mx-auto">
            {planIds.map((pid) => {
              const m = PLANS_META[pid];
              const isCurrent = user?.plan === pid;
              return (
                <Card
                  key={pid}
                  className={`relative bg-white/5 border-white/10 backdrop-blur-sm hover:border-white/30 transition-all ${
                    m.popular ? 'ring-2 ring-purple-500 scale-[1.02]' : ''
                  } ${isCurrent ? 'ring-2 ring-green-500' : ''}`}
                >
                  {m.popular && (
                    <div className="absolute -top-3 left-1/2 -translate-x-1/2">
                      <Badge className="bg-purple-600 text-white px-4 py-1">Популярный</Badge>
                    </div>
                  )}
                  {isCurrent && (
                    <div className="absolute -top-3 right-4">
                      <Badge className="bg-green-600 text-white px-3 py-1">Текущий</Badge>
                    </div>
                  )}
                  <CardHeader>
                    <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${m.color} flex items-center justify-center mb-4`}>
                      <Icon name={m.icon} size={24} className="text-white" />
                    </div>
                    <CardTitle className="text-xl text-white capitalize">{pid}</CardTitle>
                    <CardDescription className="text-gray-400">
                      {pid === 'trial' ? 'Стартовый' : pid === 'basic' ? 'Для бизнеса' : pid === 'pro' ? 'Для профессионалов' : 'Для корпораций'}
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="mb-6">
                      {pid === 'trial' ? (
                        <div className="text-3xl font-bold text-white">Бесплатно</div>
                      ) : (
                        <>
                          <div className="text-3xl font-bold text-white">
                            {yearly
                              ? `${((pid === 'basic' ? 29900 : pid === 'pro' ? 99900 : 299900) / 12).toLocaleString('ru-RU', { maximumFractionDigits: 0 })} ₽`
                              : formatPrice(
                                  pid === 'basic' ? 2990 : pid === 'pro' ? 9990 : 29990
                                )
                            }
                          </div>
                          <div className="text-sm text-gray-400">
                            {yearly ? '/месяц при оплате за год' : '/месяц'}
                          </div>
                        </>
                      )}
                    </div>

                    <div className="space-y-3 mb-6">
                      <FeatureRow icon={FEATURE_ICONS.projects} label="Проекты" value={pid === 'trial' ? '2' : pid === 'basic' ? '5' : pid === 'pro' ? '15' : '∞'} />
                      <FeatureRow icon={FEATURE_ICONS.queries_per_poll} label="Запросов/опрос" value={pid === 'trial' ? '10' : pid === 'basic' ? '30' : pid === 'pro' ? '100' : '300'} />
                      <FeatureRow icon={FEATURE_ICONS.polls_per_month} label="Опросов/месяц" value={pid === 'trial' ? '5' : pid === 'basic' ? '30' : pid === 'pro' ? '120' : '∞'} />
                      <FeatureRow icon={FEATURE_ICONS.min_interval_hours} label="Мин. интервал" value={pid === 'trial' ? '—' : pid === 'basic' ? '24ч' : pid === 'pro' ? '6ч' : '1ч'} />
                      <FeatureRow icon={FEATURE_ICONS.history_days} label="История" value={pid === 'trial' ? '7 дней' : pid === 'basic' ? '30 дней' : pid === 'pro' ? '90 дней' : '∞'} />
                      <FeatureRow icon={FEATURE_ICONS.team_members} label="Участники" value={pid === 'enterprise' ? '∞' : pid === 'pro' ? '∞' : pid === 'basic' ? '3' : '1'} />
                      <FeatureRow icon={FEATURE_ICONS.reports} label="Отчёты PDF" value={pid === 'trial' ? '5/мес' : pid === 'basic' ? '✓' : '✓'} isBool={pid !== 'trial'} />
                      <FeatureRow icon={FEATURE_ICONS.api_access} label="API" value={pid === 'pro' || pid === 'enterprise' ? '✓' : '✗'} isBool />
                      <FeatureRow icon={FEATURE_ICONS.support} label={pid === 'enterprise' ? 'Перс. менеджер' : pid === 'pro' ? 'Приоритет' : 'Чат'} value="" />
                    </div>

                    <Button
                      className={`w-full ${
                        isCurrent
                          ? 'bg-green-600 hover:bg-green-700'
                          : m.popular
                            ? 'bg-purple-600 hover:bg-purple-700'
                            : 'bg-white/10 hover:bg-white/20'
                      }`}
                      disabled={isCurrent}
                      onClick={() => {
                        if (pid === 'trial') {
                          navigate('/geo');
                        } else {
                          toast({
                            title: 'Смена тарифа',
                            description: 'Скоро будет доступно. Пока свяжитесь с поддержкой.',
                          });
                        }
                      }}
                    >
                      {isCurrent ? 'Текущий тариф' : pid === 'trial' ? 'Начать бесплатно' : 'Выбрать'}
                    </Button>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          <div className="mt-16 max-w-4xl mx-auto">
            <Card className="bg-gradient-to-br from-purple-800/60 to-blue-800/60 border-purple-500/50">
              <CardHeader className="text-center">
                <CardTitle className="text-2xl text-white">Нужно больше?</CardTitle>
                <CardDescription className="text-purple-200">
                  Для крупных проектов, SEO-агентств и white-label решений
                </CardDescription>
              </CardHeader>
              <CardContent className="text-center">
                <p className="text-purple-100 mb-6 max-w-2xl mx-auto font-medium">
                  Enterprise-тариф включает: выделенный сервер, SLA 99.9%, 
                  кастомные интеграции, персонального менеджера, 
                  возможность брендирования (white label) и неограниченные проекты.
                </p>
                <Button
                  size="lg"
                  className="bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700"
                  onClick={() => {
                    toast({
                      title: 'Свяжитесь с нами',
                      description: 'Напишите в поддержку для обсуждения Enterprise-тарифа',
                    });
                  }}
                >
                  <Icon name="MessageCircle" size={18} className="mr-2" />
                  Связаться с отделом продаж
                </Button>
              </CardContent>
            </Card>
          </div>

          <div className="mt-12 text-center text-sm text-gray-500">
            <p>Все цены указаны с НДС. При оплате за год — скидка 17%.</p>
            <p className="mt-1">Модели LLM оплачиваются отдельно по тарифам провайдера.</p>
          </div>
        </div>
      </div>
  );
}

function FeatureRow({ icon, label, value, isBool }: { icon: string; label: string; value: string; isBool?: boolean }) {
  return (
    <div className="flex items-center justify-between text-sm">
      <span className="flex items-center gap-2 text-gray-400">
        <Icon name={icon} size={14} />
        {label}
      </span>
      <span className={`font-medium ${isBool ? (value === '✓' ? 'text-green-400' : 'text-red-400') : 'text-white'}`}>
        {value}
      </span>
    </div>
  );
}
