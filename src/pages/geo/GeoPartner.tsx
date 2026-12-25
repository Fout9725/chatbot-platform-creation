import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { geoApi, GeoReferralStats, GeoReferralRow, GeoPayoutRow } from '@/lib/geo/api';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

export default function GeoPartner() {
  const navigate = useNavigate();
  const [stats, setStats] = useState<GeoReferralStats | null>(null);
  const [referrals, setReferrals] = useState<GeoReferralRow[]>([]);
  const [payouts, setPayouts] = useState<GeoPayoutRow[]>([]);
  const [copied, setCopied] = useState(false);
  const [link, setLink] = useState('');
  const [payoutLoading, setPayoutLoading] = useState(false);

  useEffect(() => {
    Promise.all([
      geoApi.referral.stats(),
      geoApi.referral.list(),
      geoApi.referral.payouts(),
      geoApi.plans.info(),
    ]).then(([s, r, p, info]) => {
      setStats(s);
      setReferrals(r.referrals);
      setPayouts(p.payouts);
      setLink(`${window.location.origin}/geo/register?ref=${info.referral.code}`);
    }).catch(() => {
      toast({ title: 'Ошибка загрузки', description: 'Не удалось загрузить партнёрские данные', variant: 'destructive' });
    });
  }, []);

  const handlePayout = async () => {
    setPayoutLoading(true);
    try {
      const res = await geoApi.referral.requestPayout();
      toast({ title: 'Запрос отправлен', description: `Выплата ${res.payout.amount.toLocaleString('ru-RU')}₽ обрабатывается` });
      const s = await geoApi.referral.stats();
      setStats(s);
    } catch (e: any) {
      toast({ title: 'Ошибка', description: e.message || 'Минимальная сумма вывода: 1 000₽', variant: 'destructive' });
    } finally {
      setPayoutLoading(false);
    }
  };

  if (!stats) {
    return (
        <div className="min-h-screen bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 flex items-center justify-center">
          <p className="text-gray-400">Загрузка...</p>
        </div>
    );
  }

  const planColors: Record<string, string> = {
    trial: 'bg-yellow-500/20 text-yellow-200',
    basic: 'bg-blue-500/20 text-blue-200',
    pro: 'bg-purple-500/20 text-purple-200',
    enterprise: 'bg-green-500/20 text-green-200',
  };

  return (
      <div className="min-h-screen bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 text-white">
        <div className="container mx-auto px-4 py-8">
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold">Партнёрский кабинет</h1>
              <p className="text-gray-400">Зарабатывайте вместе с GEO Factory</p>
            </div>
            <Button variant="outline" className="border-white/20 text-white" onClick={() => navigate('/geo')}>
              <Icon name="ArrowLeft" size={16} className="mr-2" />
              На дашборд
            </Button>
          </div>

          <div className="grid md:grid-cols-4 gap-4 mb-8">
            <Card className="bg-blue-900/30 border-blue-500/30 backdrop-blur-sm">
              <CardHeader className="pb-3">
                <CardDescription className="text-blue-300 text-xs">Всего рефералов</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold text-blue-400">{stats.total_referrals}</div>
                <p className="text-xs text-gray-400 mt-1">
                  <span className="text-green-400">+{stats.active_referrals}</span> активных
                </p>
              </CardContent>
            </Card>

            <Card className="bg-green-900/30 border-green-500/30 backdrop-blur-sm">
              <CardHeader className="pb-3">
                <CardDescription className="text-green-300 text-xs">Заработано всего</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold text-green-400">{stats.total_earnings.toLocaleString('ru-RU')}₽</div>
                <p className="text-xs text-gray-400 mt-1">За всё время</p>
              </CardContent>
            </Card>

            <Card className="bg-purple-900/30 border-purple-500/30 backdrop-blur-sm">
              <CardHeader className="pb-3">
                <CardDescription className="text-purple-300 text-xs">К выплате</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold text-purple-400">{stats.current_balance.toLocaleString('ru-RU')}₽</div>
                <p className="text-xs text-gray-400 mt-1">Доступно сейчас</p>
              </CardContent>
            </Card>

            <Card className="bg-orange-900/30 border-orange-500/30 backdrop-blur-sm">
              <CardHeader className="pb-3">
                <CardDescription className="text-orange-300 text-xs">Выплачено</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold text-orange-400">{stats.total_paid_out.toLocaleString('ru-RU')}₽</div>
                <p className="text-xs text-gray-400 mt-1">На карту</p>
              </CardContent>
            </Card>
          </div>

          <div className="bg-green-900/30 border border-green-500/30 rounded-lg p-4 mb-8 backdrop-blur-sm">
            <p className="text-sm text-green-300">
              <strong>Ваша комиссия: 10–30%</strong> от каждого платежа рефералов, пожизненно!
              Чем больше рефералов, тем выше процент.{' '}
              <span className="text-green-400">5+ рефералов → 20% · 10+ → 30% · 20+ → 40%</span>
            </p>
          </div>

          <Tabs defaultValue="referrals" className="space-y-6">
            <TabsList className="bg-white/5 border border-white/10">
              <TabsTrigger value="referrals" className="data-[state=active]:bg-white/10">
                <Icon name="Users" size={16} className="mr-2" />
                Рефералы
              </TabsTrigger>
              <TabsTrigger value="link" className="data-[state=active]:bg-white/10">
                <Icon name="Link" size={16} className="mr-2" />
                Реф. ссылка
              </TabsTrigger>
              <TabsTrigger value="payouts" className="data-[state=active]:bg-white/10">
                <Icon name="Wallet" size={16} className="mr-2" />
                Выплаты
              </TabsTrigger>
            </TabsList>

            <TabsContent value="referrals">
              <Card className="bg-white/5 border-white/10 backdrop-blur-sm">
                <CardHeader>
                  <CardTitle className="text-white">Последние рефералы</CardTitle>
                  <CardDescription>Пользователи, зарегистрировавшиеся по вашей ссылке</CardDescription>
                </CardHeader>
                <CardContent>
                  {referrals.length === 0 ? (
                    <p className="text-gray-400 text-center py-8">
                      У вас пока нет рефералов. Поделитесь ссылкой и начните зарабатывать!
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {referrals.map((ref) => (
                        <div key={ref.id} className="flex items-center justify-between p-4 bg-white/5 rounded-lg border border-white/10">
                          <div className="flex items-center gap-4">
                            <div className="bg-purple-600/20 p-2 rounded-full">
                              <Icon name="User" size={20} className="text-purple-400" />
                            </div>
                            <div>
                              <p className="font-semibold text-white">{ref.referred_company}</p>
                              <p className="text-xs text-gray-400">{new Date(ref.created_at).toLocaleDateString('ru-RU')}</p>
                            </div>
                          </div>
                          <div className="flex items-center gap-3">
                            <Badge className={planColors[ref.referred_plan] || 'bg-gray-500/20 text-gray-200'}>
                              {ref.referred_plan}
                            </Badge>
                            <div className="text-right">
                              <p className="text-lg font-bold text-green-400">+{ref.lifetime_earnings.toLocaleString('ru-RU')}₽</p>
                              <p className="text-xs text-gray-400">заработано</p>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="link">
              <Card className="bg-gradient-to-br from-green-900/30 to-emerald-900/30 border-green-500/30 backdrop-blur-sm">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-white">
                    <Icon name="Link" className="text-green-400" />
                    Ваша реферальная ссылка
                  </CardTitle>
                  <CardDescription>Делитесь этой ссылкой, чтобы приглашать новых пользователей</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex gap-2">
                    <Input value={link} readOnly className="font-mono text-sm bg-white/10 border-white/20 text-white" />
                    <Button
                      onClick={() => {
                        navigator.clipboard.writeText(link);
                        setCopied(true);
                        toast({ title: 'Скопировано!' });
                        setTimeout(() => setCopied(false), 2000);
                      }}
                      className="shrink-0 bg-green-600 hover:bg-green-700"
                    >
                      <Icon name={copied ? 'Check' : 'Copy'} size={18} className="mr-2" />
                      {copied ? 'Скопировано' : 'Копировать'}
                    </Button>
                  </div>

                  <div className="grid md:grid-cols-2 gap-4 pt-4">
                    <div className="flex items-start gap-3 p-4 bg-white/5 rounded-lg border border-white/10">
                      <Icon name="Share2" size={20} className="text-blue-400 mt-0.5" />
                      <div>
                        <p className="font-semibold text-sm text-white">Делитесь везде</p>
                        <p className="text-xs text-gray-400 mt-1">Telegram, VK, соцсети, email рассылки</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 p-4 bg-white/5 rounded-lg border border-white/10">
                      <Icon name="Percent" size={20} className="text-green-400 mt-0.5" />
                      <div>
                        <p className="font-semibold text-sm text-white">до 30% комиссия</p>
                        <p className="text-xs text-gray-400 mt-1">От всех платежей, пожизненно</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 p-4 bg-white/5 rounded-lg border border-white/10">
                      <Icon name="TrendingUp" size={20} className="text-purple-400 mt-0.5" />
                      <div>
                        <p className="font-semibold text-sm text-white">Пассивный доход</p>
                        <p className="text-xs text-gray-400 mt-1">Получайте доход от рефералов каждый месяц</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 p-4 bg-white/5 rounded-lg border border-white/10">
                      <Icon name="Wallet" size={20} className="text-orange-400 mt-0.5" />
                      <div>
                        <p className="font-semibold text-sm text-white">Быстрые выплаты</p>
                        <p className="text-xs text-gray-400 mt-1">Еженедельно на любую карту</p>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="payouts">
              <Card className="bg-white/5 border-white/10 backdrop-blur-sm">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="text-white">История выплат</CardTitle>
                      <CardDescription>Ваши выводы средств</CardDescription>
                    </div>
                    <Button
                      onClick={handlePayout}
                      disabled={payoutLoading || stats.current_balance < 1000}
                      className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700"
                    >
                      <Icon name="ArrowUpRight" size={16} className="mr-2" />
                      {payoutLoading ? 'Обработка...' : `Вывести ${stats.current_balance.toLocaleString('ru-RU')}₽`}
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {payouts.length === 0 ? (
                    <p className="text-gray-400 text-center py-8">История выплат пуста</p>
                  ) : (
                    <div className="space-y-3">
                      {payouts.map((p) => (
                        <div key={p.id} className="flex items-center justify-between p-4 bg-white/5 rounded-lg border border-white/10">
                          <div>
                            <p className="font-semibold text-white">
                              {new Date(p.period_start).toLocaleDateString('ru-RU')} — {new Date(p.period_end).toLocaleDateString('ru-RU')}
                            </p>
                            <p className="text-xs text-gray-400">{new Date(p.created_at).toLocaleDateString('ru-RU')}</p>
                          </div>
                          <div className="flex items-center gap-3">
                            <Badge className={p.status === 'paid' ? 'bg-green-600' : 'bg-yellow-600'}>
                              {p.status === 'paid' ? 'Выплачено' : 'В обработке'}
                            </Badge>
                            <div className="text-lg font-bold text-green-400">
                              +{p.amount.toLocaleString('ru-RU')}₽
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      </div>
  );
}
