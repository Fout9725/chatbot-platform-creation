import { ReactNode, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useGeoAuth } from '@/contexts/GeoAuthContext';
import Icon from '@/components/ui/icon';
import { Button } from '@/components/ui/button';
import ProjectSwitcher from './ProjectSwitcher';

const NAV = [
  { to: '/geo', label: 'Дашборд', icon: 'LayoutDashboard', end: true },
  { to: '/geo/queries', label: 'Запросы', icon: 'Search' },
  { to: '/geo/brands', label: 'Бренды', icon: 'Tag' },
  { to: '/geo/content', label: 'Контент', icon: 'FileText' },
  { to: '/geo/publications', label: 'Публикации', icon: 'Send' },
  { to: '/geo/sources', label: 'Источники', icon: 'Link' },
  { to: '/geo/recommendations', label: 'Рекомендации', icon: 'ListChecks' },
  { to: '/geo/tracking', label: 'AI-трекинг', icon: 'Sparkles' },

  { to: '/geo/guide', label: 'Гайд', icon: 'BookOpen' },
  { to: '/geo/pricing', label: 'Тарифы', icon: 'CreditCard' },
  { to: '/geo/partner', label: 'Партнёрство', icon: 'Users' },
  { to: '/geo/settings', label: 'Настройки', icon: 'Settings' },
];

export default function GeoLayout({ children }: { children: ReactNode }) {
  const { user, logout } = useGeoAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const onLogout = () => {
    logout();
    navigate('/geo/login');
  };

  const closeSidebar = () => setSidebarOpen(false);

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/30 z-30 md:hidden"
          onClick={closeSidebar}
          role="dialog"
          aria-label="Закрыть меню"
        />
      )}

      {/* Sidebar */}
      <aside
        className={`
          fixed md:static inset-y-0 left-0 z-40 w-64 bg-white border-r flex flex-col
          transition-transform duration-200 ease-in-out
          ${sidebarOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}
        `}
      >
        <div className="flex items-center justify-between p-4 border-b md:p-6">
          <Link to="/geo" className="flex items-center gap-2" onClick={closeSidebar}>
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center">
              <Icon name="Sparkles" size={20} className="text-white" />
            </div>
            <div>
              <div className="font-bold leading-tight">GEO Factory</div>
              <div className="text-xs text-slate-500">Упоминания в ИИ</div>
            </div>
          </Link>
          <button
            onClick={closeSidebar}
            className="md:hidden p-1 text-slate-400 hover:text-slate-600"
            aria-label="Закрыть меню"
          >
            <Icon name="X" size={20} />
          </button>
        </div>

        <div className="pt-3">
          <ProjectSwitcher />
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              onClick={closeSidebar}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition ${
                  isActive
                    ? 'bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-medium shadow-md shadow-indigo-500/30'
                    : 'text-slate-600 hover:bg-slate-50'
                }`
              }
            >
              <Icon name={n.icon} size={18} />
              {n.label}
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t">
          <div className="px-3 py-2 mb-2">
            <div className="text-sm font-medium truncate">{user?.company}</div>
            <div className="text-xs text-slate-500 truncate">{user?.email}</div>
          </div>
          <Link
            to="/"
            className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm text-slate-600 hover:bg-slate-50 transition mb-1"
            onClick={closeSidebar}
          >
            <Icon name="Home" size={16} />
            На главную
          </Link>
          <Button variant="ghost" size="sm" className="w-full justify-start" onClick={onLogout}>
            <Icon name="LogOut" size={16} className="mr-2" />
            Выйти
          </Button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-auto min-w-0">
        {/* Mobile top bar with hamburger */}
        <div className="sticky top-0 z-20 md:hidden flex items-center gap-3 bg-white border-b px-4 py-3">
          <button onClick={() => setSidebarOpen(true)} className="p-1 text-slate-600" aria-label="Открыть меню">
            <Icon name="Menu" size={22} />
          </button>
          <div className="font-bold text-sm">GEO Factory</div>
        </div>
        {children}
      </main>
    </div>
  );
}