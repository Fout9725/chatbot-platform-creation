import { useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import Icon from '@/components/ui/icon';
import { useToast } from '@/hooks/use-toast';
import { useAuth } from '@/contexts/AuthContext';

interface Tenant {
  id: string;
  name: string;
  plan: string;
  poll_enabled: boolean;
  poll_interval_hours: number;
  pub_check_enabled: boolean;
  pub_check_interval_hours: number;
  created_at: string;
  user_count?: number;
  brand_count?: number;
  query_count?: number;
  project_count?: number;
}

interface GeoUser {
  id: string;
  tenant_id: string;
  email: string;
  is_owner: boolean;
  is_active: boolean;
  tenant_name?: string;
  created_at: string;
}

interface Brand {
  id: string;
  tenant_id: string;
  tenant_name?: string;
  project_name?: string;
  name: string;
  is_own: boolean;
  created_at: string;
}

interface Query {
  id: string;
  tenant_id: string;
  tenant_name?: string;
  text: string;
  language: string;
  is_active: boolean;
  created_at: string;
}

interface Project {
  id: string;
  tenant_id: string;
  tenant_name?: string;
  name: string;
  is_default: boolean;
  brand_count?: number;
  query_count?: number;
  created_at: string;
}

interface CronRun {
  id: string;
  kind: string;
  tenants_processed: number;
  queries_polled: number;
  responses_collected: number;
  mentions_found: number;
  pubs_checked: number;
  errors: number;
  duration_ms: number;
  started_at: string;
  finished_at: string;
}

interface GeoStats {
  tenants: number;
  users: number;
  brands: number;
  queries: number;
  projects: number;
  mentions: number;
  llm_responses: number;
  schedule_runs: number;
}

type SubTab = 'tenants' | 'users' | 'brands' | 'queries' | 'projects' | 'cron' | 'stats';

const AdminGeoTab = () => {
  const { toast } = useToast();
  const { user } = useAuth();
  const [subTab, setSubTab] = useState<SubTab>('stats');
  const [loading, setLoading] = useState(false);
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [geoUsers, setGeoUsers] = useState<GeoUser[]>([]);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [queries, setQueries] = useState<Query[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [cronRuns, setCronRuns] = useState<CronRun[]>([]);
  const [stats, setStats] = useState<GeoStats | null>(null);
  const [tenantFilter, setTenantFilter] = useState<string>('all');

  const adminEmail = user?.email || '';

  const apiFetch = async (action: string, method = 'GET', body?: any) => {
    const opts: RequestInit = {
      method,
      headers: {
        'Content-Type': 'application/json',
        'X-Admin-Email': adminEmail,
      },
    };
    if (body) opts.body = JSON.stringify(body);
    const params = new URLSearchParams({ action });
    if (tenantFilter !== 'all') params.set('tenant_id', tenantFilter);
    const res = await fetch(`/api/geo-admin?${params}`, opts);
    return res.json();
  };

  const loadStats = async () => {
    setLoading(true);
    try {
      const data = await apiFetch('stats');
      if (data.stats) setStats(data.stats);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const loadTenants = async () => {
    setLoading(true);
    try {
      const data = await apiFetch('tenants');
      if (data.tenants) setTenants(data.tenants);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const loadUsers = async () => {
    setLoading(true);
    try {
      const data = await apiFetch('users');
      if (data.users) setGeoUsers(data.users);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const loadBrands = async () => {
    setLoading(true);
    try {
      const data = await apiFetch('brands');
      if (data.brands) setBrands(data.brands);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const loadQueries = async () => {
    setLoading(true);
    try {
      const data = await apiFetch('queries');
      if (data.queries) setQueries(data.queries);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const loadProjects = async () => {
    setLoading(true);
    try {
      const data = await apiFetch('projects');
      if (data.projects) setProjects(data.projects);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  const loadCronRuns = async () => {
    setLoading(true);
    try {
      const data = await apiFetch('cron_runs');
      if (data.cron_runs) setCronRuns(data.cron_runs);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  };

  useEffect(() => {
    switch (subTab) {
      case 'stats': loadStats(); break;
      case 'tenants': loadTenants(); break;
      case 'users': loadUsers(); break;
      case 'brands': loadBrands(); break;
      case 'queries': loadQueries(); break;
      case 'projects': loadProjects(); break;
      case 'cron': loadCronRuns(); break;
    }
  }, [subTab, tenantFilter]);

  const handleDeleteTenant = async (id: string, name: string) => {
    if (!confirm(`Удалить тенант "${name}" и все его данные? Это необратимо.`)) return;
    const data = await apiFetch('delete_tenant', 'POST', { id });
    if (data.success) {
      toast({ title: 'Тенант удалён' });
      loadTenants();
    } else {
      toast({ title: 'Ошибка', description: data.error, variant: 'destructive' });
    }
  };

  const handleDeleteUser = async (id: string) => {
    if (!confirm('Удалить пользователя?')) return;
    const data = await apiFetch('delete_user', 'POST', { id });
    if (data.success) {
      toast({ title: 'Пользователь удалён' });
      loadUsers();
    } else {
      toast({ title: 'Ошибка', description: data.error, variant: 'destructive' });
    }
  };

  const handleToggleUserActive = async (id: string, is_active: boolean) => {
    const data = await apiFetch('update_user', 'PUT', { id, is_active: !is_active });
    if (data.user) {
      toast({ title: is_active ? 'Пользователь заблокирован' : 'Пользователь разблокирован' });
      loadUsers();
    }
  };

  const SubTabButton = ({ value, icon, label }: { value: SubTab; icon: string; label: string }) => (
    <Button
      variant={subTab === value ? 'default' : 'ghost'}
      size="sm"
      onClick={() => setSubTab(value)}
      className={subTab === value ? 'bg-white/10 text-white' : 'text-gray-300'}
    >
      <Icon name={icon} size={14} className="mr-1.5" />
      {label}
    </Button>
  );

  const planBadge = (plan: string) => {
    const colors: Record<string, string> = {
      trial: 'bg-yellow-500/20 text-yellow-200',
      basic: 'bg-blue-500/20 text-blue-200',
      pro: 'bg-purple-500/20 text-purple-200',
      enterprise: 'bg-green-500/20 text-green-200',
    };
    return <Badge className={colors[plan] || 'bg-gray-500/20 text-gray-200'}>{plan}</Badge>;
  };

  const formatDate = (d: string) => {
    try {
      return new Date(d).toLocaleString('ru-RU');
    } catch {
      return d;
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2 mb-4">
        <SubTabButton value="stats" icon="BarChart3" label="Статистика" />
        <SubTabButton value="tenants" icon="Building2" label="Тенанты" />
        <SubTabButton value="users" icon="Users" label="Пользователи" />
        <SubTabButton value="brands" icon="Tag" label="Бренды" />
        <SubTabButton value="queries" icon="Search" label="Запросы" />
        <SubTabButton value="projects" icon="FolderKanban" label="Проекты" />
        <SubTabButton value="cron" icon="Clock" label="Cron" />
      </div>

      {subTab !== 'cron' && subTab !== 'stats' && (
        <div className="mb-4">
          <Select value={tenantFilter} onValueChange={setTenantFilter}>
            <SelectTrigger className="w-64 bg-white/5 border-white/10 text-white">
              <SelectValue placeholder="Все тенанты" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Все тенанты</SelectItem>
              {tenants.map(t => (
                <SelectItem key={t.id} value={t.id}>{t.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}

      {loading && <div className="text-gray-400">Загрузка...</div>}

      {subTab === 'stats' && stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { label: 'Тенанты', value: stats.tenants, icon: 'Building2' },
            { label: 'Пользователи GEO', value: stats.users, icon: 'Users' },
            { label: 'Бренды', value: stats.brands, icon: 'Tag' },
            { label: 'Запросы', value: stats.queries, icon: 'Search' },
            { label: 'Проекты', value: stats.projects, icon: 'FolderKanban' },
            { label: 'Упоминания', value: stats.mentions, icon: 'MessageSquare' },
            { label: 'LLM ответы', value: stats.llm_responses, icon: 'Brain' },
            { label: 'Запуски cron', value: stats.schedule_runs, icon: 'Clock' },
          ].map(s => (
            <Card key={s.label} className="bg-white/5 border-white/10">
              <CardContent className="p-4 text-center">
                <Icon name={s.icon} size={24} className="mx-auto mb-2 text-blue-400" />
                <div className="text-2xl font-bold text-white">{s.value}</div>
                <div className="text-sm text-gray-400">{s.label}</div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {subTab === 'tenants' && (
        <div className="space-y-3">
          {tenants.map(t => (
            <Card key={t.id} className="bg-white/5 border-white/10">
              <CardContent className="p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-white font-semibold">{t.name}</h3>
                    <div className="text-sm text-gray-400 mt-1">
                      ID: {t.id.slice(0, 8)}... | План: {planBadge(t.plan)}
                    </div>
                    <div className="flex gap-4 mt-2 text-xs text-gray-400">
                      <span>👥 {t.user_count ?? '?'} users</span>
                      <span>🏷️ {t.brand_count ?? '?'} brands</span>
                      <span>🔍 {t.query_count ?? '?'} queries</span>
                      <span>📁 {t.project_count ?? '?'} projects</span>
                    </div>
                    <div className="text-xs text-gray-500 mt-1">
                      Создан: {formatDate(t.created_at)}
                      {t.poll_enabled ? ` | Poll: каждые ${t.poll_interval_hours || 24}ч` : ' | Poll: выкл'}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-red-400 hover:text-red-300"
                      onClick={() => handleDeleteTenant(t.id, t.name)}
                    >
                      <Icon name="Trash2" size={16} />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {subTab === 'users' && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-white/10">
                <th className="text-left p-2">Email</th>
                <th className="text-left p-2">Тенант</th>
                <th className="text-center p-2">Владелец</th>
                <th className="text-center p-2">Активен</th>
                <th className="text-left p-2">Создан</th>
                <th className="text-center p-2">Действия</th>
              </tr>
            </thead>
            <tbody>
              {geoUsers.map(u => (
                <tr key={u.id} className="border-b border-white/5 text-white hover:bg-white/5">
                  <td className="p-2">{u.email}</td>
                  <td className="p-2 text-gray-400">{u.tenant_name || u.tenant_id.slice(0, 8)}</td>
                  <td className="p-2 text-center">
                    {u.is_owner ? <Badge className="bg-amber-500/20 text-amber-200">Owner</Badge> : '-'}
                  </td>
                  <td className="p-2 text-center">
                    <Badge className={u.is_active ? 'bg-green-500/20 text-green-200' : 'bg-red-500/20 text-red-200'}>
                      {u.is_active ? 'Да' : 'Нет'}
                    </Badge>
                  </td>
                  <td className="p-2 text-gray-400">{formatDate(u.created_at)}</td>
                  <td className="p-2 text-center">
                    <div className="flex justify-center gap-1">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleToggleUserActive(u.id, u.is_active)}
                      >
                        <Icon name={u.is_active ? 'Lock' : 'Unlock'} size={14} />
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-red-400 hover:text-red-300"
                        onClick={() => handleDeleteUser(u.id)}
                      >
                        <Icon name="Trash2" size={14} />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === 'brands' && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-white/10">
                <th className="text-left p-2">Название</th>
                <th className="text-left p-2">Тенант</th>
                <th className="text-left p-2">Проект</th>
                <th className="text-center p-2">Свой</th>
                <th className="text-left p-2">Создан</th>
              </tr>
            </thead>
            <tbody>
              {brands.map(b => (
                <tr key={b.id} className="border-b border-white/5 text-white hover:bg-white/5">
                  <td className="p-2 font-medium">{b.name}</td>
                  <td className="p-2 text-gray-400">{b.tenant_name || b.tenant_id.slice(0, 8)}</td>
                  <td className="p-2 text-gray-400">{b.project_name || '-'}</td>
                  <td className="p-2 text-center">
                    <Badge className={b.is_own ? 'bg-green-500/20 text-green-200' : 'bg-gray-500/20 text-gray-200'}>
                      {b.is_own ? 'Свой' : 'Конкурент'}
                    </Badge>
                  </td>
                  <td className="p-2 text-gray-400">{formatDate(b.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === 'queries' && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-white/10">
                <th className="text-left p-2">Текст запроса</th>
                <th className="text-left p-2">Тенант</th>
                <th className="text-center p-2">Язык</th>
                <th className="text-center p-2">Активен</th>
                <th className="text-left p-2">Категория</th>
                <th className="text-left p-2">Создан</th>
              </tr>
            </thead>
            <tbody>
              {queries.map(q => (
                <tr key={q.id} className="border-b border-white/5 text-white hover:bg-white/5">
                  <td className="p-2 max-w-xs truncate">{q.text}</td>
                  <td className="p-2 text-gray-400">{q.tenant_name || q.tenant_id.slice(0, 8)}</td>
                  <td className="p-2 text-center">{q.language}</td>
                  <td className="p-2 text-center">
                    <Badge className={q.is_active ? 'bg-green-500/20 text-green-200' : 'bg-gray-500/20 text-gray-200'}>
                      {q.is_active ? 'Да' : 'Нет'}
                    </Badge>
                  </td>
                  <td className="p-2 text-gray-400">{q.category || '-'}</td>
                  <td className="p-2 text-gray-400">{formatDate(q.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === 'projects' && (
        <div className="space-y-3">
          {projects.map(p => (
            <Card key={p.id} className="bg-white/5 border-white/10">
              <CardContent className="p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-white font-semibold">
                      {p.name}
                      {p.is_default && <Badge className="ml-2 bg-blue-500/20 text-blue-200">Основной</Badge>}
                    </h3>
                    <div className="text-sm text-gray-400 mt-1">
                      Тенант: {p.tenant_name || p.tenant_id.slice(0, 8)}
                    </div>
                    <div className="flex gap-4 mt-1 text-xs text-gray-400">
                      <span>🏷️ {p.brand_count ?? 0} брендов</span>
                      <span>🔍 {p.query_count ?? 0} запросов</span>
                    </div>
                  </div>
                  <div className="text-xs text-gray-500">
                    {formatDate(p.created_at)}
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {subTab === 'cron' && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-white/10">
                <th className="text-left p-2">Тип</th>
                <th className="text-center p-2">Тенантов</th>
                <th className="text-center p-2">Запросов</th>
                <th className="text-center p-2">Ответов</th>
                <th className="text-center p-2">Упоминаний</th>
                <th className="text-center p-2">Проверок</th>
                <th className="text-center p-2">Ошибок</th>
                <th className="text-center p-2">Длит. (мс)</th>
                <th className="text-left p-2">Начало</th>
              </tr>
            </thead>
            <tbody>
              {cronRuns.map(c => (
                <tr key={c.id} className="border-b border-white/5 text-white hover:bg-white/5 text-xs">
                  <td className="p-2"><Badge>{c.kind}</Badge></td>
                  <td className="p-2 text-center">{c.tenants_processed}</td>
                  <td className="p-2 text-center">{c.queries_polled}</td>
                  <td className="p-2 text-center">{c.responses_collected}</td>
                  <td className="p-2 text-center">{c.mentions_found}</td>
                  <td className="p-2 text-center">{c.pubs_checked}</td>
                  <td className="p-2 text-center">
                    <span className={c.errors > 0 ? 'text-red-400' : ''}>{c.errors}</span>
                  </td>
                  <td className="p-2 text-center">{c.duration_ms}</td>
                  <td className="p-2 text-gray-400">{formatDate(c.started_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default AdminGeoTab;
