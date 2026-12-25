import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { geoApi } from '@/lib/geo/api';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import Icon from '@/components/ui/icon';
import { toast } from '@/hooks/use-toast';

export default function GeoReferralBanner() {
  const navigate = useNavigate();
  const [stats, setStats] = useState<{ total_referrals: number; current_balance: number; total_earnings: number } | null>(null);
  const [code, setCode] = useState('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    geoApi.referral.stats().then(setStats).catch(() => {});
    geoApi.settings.get().then(r => {
      if (r.settings.plan === 'pro' || r.settings.plan === 'enterprise') {
        setCode(`${window.location.origin}/geo/register?ref=PLACEHOLDER`);
      }
    }).catch(() => {});
    geoApi.plans.info().then(r => {
      setCode(`${window.location.origin}/geo/register?ref=${r.referral.code}`);
    }).catch(() => {});
  }, []);

  if (!stats) return null;

  const commissionText = '10–30%';

  return (
    <Card className="bg-gradient-to-r from-green-900/40 to-emerald-900/40 border-green-500/30 backdrop-blur-sm">
      <CardContent className="p-4">
        <div className="flex items-start gap-4">
          <div className="bg-green-600/20 p-2.5 rounded-xl hidden sm:block">
            <Icon name="Gift" size={24} className="text-green-400" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <h3 className="font-semibold text-white text-sm">Зарабатывайте с GEO Factory</h3>
              <Badge className="bg-green-600 text-white text-xs">до {commissionText}</Badge>
            </div>
            <p className="text-xs text-gray-400 mb-3">
              Приводите друзей и получайте {commissionText} с их платежей пожизненно
            </p>
            {code ? (
              <div className="flex gap-2 max-w-md">
                <Input
                  value={code}
                  readOnly
                  className="font-mono text-xs bg-white/10 border-white/20 text-white h-8"
                />
                <Button
                  size="sm"
                  variant="outline"
                  className="shrink-0 h-8 border-white/20 text-white hover:bg-white/10"
                  onClick={() => {
                    navigator.clipboard.writeText(code);
                    setCopied(true);
                    toast({ title: 'Скопировано!' });
                    setTimeout(() => setCopied(false), 2000);
                  }}
                >
                  <Icon name={copied ? 'Check' : 'Copy'} size={14} />
                </Button>
              </div>
            ) : (
              <p className="text-xs text-gray-500">Загружаем реферальную ссылку...</p>
            )}
          </div>
          <div className="flex items-center gap-4 shrink-0">
            <div className="text-right hidden sm:block">
              <div className="text-lg font-bold text-green-400">{stats.total_referrals}</div>
              <div className="text-xs text-gray-400">рефералов</div>
            </div>
            <div className="text-right hidden sm:block">
              <div className="text-lg font-bold text-green-400">{stats.current_balance.toLocaleString('ru-RU')}₽</div>
              <div className="text-xs text-gray-400">на балансе</div>
            </div>
            <Button
              size="sm"
              className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700 shrink-0"
              onClick={() => navigate('/geo/partner')}
            >
              <Icon name="TrendingUp" size={14} className="mr-1" />
              Кабинет
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
