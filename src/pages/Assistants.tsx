import { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Button } from '@/components/ui/button';
import Icon from '@/components/ui/icon';
import SiteFooter from '@/components/landing/SiteFooter';
import AuthModal from '@/components/modals/AuthModal';
import { useAuth } from '@/contexts/AuthContext';
import { getUrl } from '@/config/api';

interface Assistant {
  id: string;
  name: string;
  category: string;
  chats: number;
  users: number;
  favorites: number;
  trend: number;
  verified: boolean;
  description: string;
  model: string;
}

interface Category {
  id: number;
  name: string;
  count: number;
  icon: string;
}

interface ApiResponse {
  assistants: Assistant[];
  categories: Category[];
  total: number;
}

function formatNumber(n: number): string {
  if (n >= 1000000) return (n / 1000000).toFixed(1).replace(/\.0$/, '') + 'M';
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  return n.toString();
}

const categoryGradients: Record<string, string> = {
  'Психология': 'from-pink-500 to-rose-600',
  'Бизнес': 'from-blue-600 to-indigo-700',
  'Продуктивность': 'from-emerald-500 to-teal-600',
  'Маркетинг': 'from-amber-500 to-orange-600',
  'Здоровье': 'from-red-500 to-pink-600',
  'Образование': 'from-violet-500 to-purple-600',
  'Развлечения': 'from-orange-500 to-red-600',
  'Копирайтинг': 'from-cyan-500 to-blue-600',
  'Творчество': 'from-fuchsia-500 to-pink-600',
  'Финансы': 'from-green-500 to-emerald-600',
  'Юриспруденция': 'from-indigo-500 to-violet-600',
  'Другое': 'from-slate-500 to-slate-600',
};

const Assistants = () => {
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();
  const [data, setData] = useState<ApiResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeCategory, setActiveCategory] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isAuthOpen, setIsAuthOpen] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const params = new URLSearchParams();
        if (activeCategory) params.set('category', activeCategory);
        const r = await fetch(`${getUrl('assistants')}?${params}`);
        const d = await r.json();
        setData(d);
      } catch (e) {
        console.error('Failed to load assistants:', e);
      } finally {
        setLoading(false);
      }
    })();
  }, [activeCategory]);

  const filteredAssistants = useMemo(() => {
    if (!data) return [];
    if (!searchQuery) return data.assistants;
    const q = searchQuery.toLowerCase();
    return data.assistants.filter(
      (a) =>
        a.name.toLowerCase().includes(q) ||
        a.description.toLowerCase().includes(q) ||
        a.category.toLowerCase().includes(q),
    );
  }, [data, searchQuery]);

  const topAssistants = useMemo(() => {
    return [...filteredAssistants].sort((a, b) => b.chats - a.chats).slice(0, 12);
  }, [filteredAssistants]);

  const trending = useMemo(() => {
    return [...filteredAssistants]
      .filter((a) => a.trend > 0)
      .sort((a, b) => b.trend - a.trend)
      .slice(0, 6);
  }, [filteredAssistants]);

  const newAssistants = useMemo(() => {
    return filteredAssistants.slice(0, 4);
  }, [filteredAssistants]);

  const handleOpenAssistant = (id: string) => {
    navigate(`/assistants/${id}`);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-50 bg-white border-b border-slate-200">
        <div className="container mx-auto px-4 py-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <button onClick={() => navigate('/')} className="flex items-center gap-2">
                <div className="w-9 h-9 rounded-lg bg-blue-600 flex items-center justify-center">
                  <Icon name="Bot" className="text-white" size={20} />
                </div>
                <span className="text-lg font-bold text-slate-900 hidden sm:inline">
                  Ассистенты
                </span>
              </button>
            </div>

            <nav className="hidden md:flex items-center gap-1">
              <Button variant="ghost" size="sm" onClick={() => navigate('/')}>
                Платформа
              </Button>
              <Button variant="ghost" size="sm" onClick={() => navigate('/catalog')}>
                Каталог
              </Button>
              <Button variant="ghost" size="sm" onClick={() => navigate('/pricing')}>
                Тарифы
              </Button>
              <Button
                size="sm"
                className="ml-3 bg-blue-600 hover:bg-blue-500 text-white"
                onClick={() => {
                  if (!isAuthenticated) setIsAuthOpen(true);
                  else navigate('/my-bots');
                }}
              >
                <Icon name="User" size={15} className="mr-1.5" />
                {isAuthenticated ? user?.name || 'Кабинет' : 'Войти'}
              </Button>
            </nav>

            <div className="md:hidden flex items-center gap-2">
              <Button
                size="sm"
                className="bg-blue-600 hover:bg-blue-500 text-white"
                onClick={() => {
                  if (!isAuthenticated) setIsAuthOpen(true);
                  else navigate('/my-bots');
                }}
              >
                <Icon name="User" size={16} />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              >
                <Icon name={mobileMenuOpen ? 'X' : 'Menu'} size={20} />
              </Button>
            </div>
          </div>

          {mobileMenuOpen && (
            <div className="md:hidden mt-3 pt-3 border-t border-slate-100 space-y-1">
              <Button
                variant="ghost"
                className="w-full justify-start"
                onClick={() => {
                  navigate('/');
                  setMobileMenuOpen(false);
                }}
              >
                <Icon name="Bot" size={16} className="mr-2" /> Платформа
              </Button>
              <Button
                variant="ghost"
                className="w-full justify-start"
                onClick={() => {
                  navigate('/catalog');
                  setMobileMenuOpen(false);
                }}
              >
                <Icon name="Store" size={16} className="mr-2" /> Каталог
              </Button>
              <Button
                variant="ghost"
                className="w-full justify-start"
                onClick={() => {
                  navigate('/pricing');
                  setMobileMenuOpen(false);
                }}
              >
                <Icon name="CreditCard" size={16} className="mr-2" /> Тарифы
              </Button>
            </div>
          )}
        </div>
      </header>

      <section className="bg-gradient-to-br from-blue-600 via-blue-700 to-indigo-800 text-white">
        <div className="container mx-auto px-4 py-16 md:py-24">
          <div className="max-w-3xl mx-auto text-center">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5 }}
            >
              <h1 className="text-3xl md:text-5xl font-bold mb-4">
                Маркетплейс ИИ-ассистентов
              </h1>
              <p className="text-blue-100 text-base md:text-lg mb-8 max-w-xl mx-auto">
                {data ? `${data.total}+ готовых ИИ-ассистентов на собственных нейросетях` : 'Загрузка...'}
              </p>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.15 }}
              className="relative max-w-xl mx-auto"
            >
              <Icon
                name="Search"
                size={18}
                className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"
              />
              <input
                type="text"
                placeholder="Поиск ассистентов по названию, описанию, автору..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-11 pr-4 py-3.5 rounded-xl bg-white/10 border border-white/20 text-white placeholder-blue-200/60 text-sm focus:outline-none focus:ring-2 focus:ring-white/30 focus:border-white/30 transition-all"
              />
              {searchQuery && (
                <button
                  onClick={() => setSearchQuery('')}
                  className="absolute right-4 top-1/2 -translate-y-1/2 text-blue-200 hover:text-white"
                >
                  <Icon name="X" size={16} />
                </button>
              )}
            </motion.div>
          </div>
        </div>
      </section>

      {data && (
        <section className="container mx-auto px-4 py-6">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { icon: 'Bot', label: 'Ассистентов', value: data.total, cls: 'bg-blue-100 text-blue-600' },
              { icon: 'Layers', label: 'Категорий', value: data.categories.length, cls: 'bg-violet-100 text-violet-600' },
              {
                icon: 'TrendingUp',
                label: 'В тренде',
                value: data.assistants.filter((a) => a.trend > 0).length,
                cls: 'bg-emerald-100 text-emerald-600',
              },
              {
                icon: 'MessageCircle',
                label: 'Всего чатов',
                value: formatNumber(data.assistants.reduce((s, a) => s + a.chats, 0)),
                cls: 'bg-amber-100 text-amber-600',
              },
            ].map((stat) => (
              <div
                key={stat.label}
                className="bg-white rounded-xl border border-slate-200 p-4 flex items-center gap-3"
              >
                <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${stat.cls}`}>
                  <Icon name={stat.icon} size={20} />
                </div>
                <div>
                  <div className="text-xl font-bold text-slate-900">{stat.value}</div>
                  <div className="text-xs text-slate-500">{stat.label}</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="container mx-auto px-4 pb-8">
        <div className="flex flex-wrap gap-2 mb-8">
          <button
            onClick={() => setActiveCategory('')}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              !activeCategory
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
            }`}
          >
            Все
          </button>
          {data?.categories.map((cat) => (
            <button
              key={cat.id}
              onClick={() =>
                setActiveCategory(activeCategory === cat.name ? '' : cat.name)
              }
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                activeCategory === cat.name
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
              }`}
            >
              {cat.name}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-20">
            <div className="w-10 h-10 border-2 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
          </div>
        ) : !data ? (
          <div className="text-center py-20 text-slate-500">
            Не удалось загрузить ассистентов
          </div>
        ) : (
          <>
            <div className="mb-12">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">
                    Топ ассистентов
                  </h2>
                  <p className="text-sm text-slate-500 mt-1">
                    Самые популярные по числу чатов
                  </p>
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                {topAssistants.map((a, idx) => (
                  <motion.div
                    key={a.id}
                    initial={{ opacity: 0, y: 15 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.3, delay: idx * 0.04 }}
                    onClick={() => handleOpenAssistant(a.id)}
                    className="bg-white rounded-xl border border-slate-200 overflow-hidden hover:shadow-lg hover:-translate-y-0.5 transition-all duration-200 cursor-pointer group"
                  >
                    <div
                      className={`h-24 bg-gradient-to-br ${
                        categoryGradients[a.category] || 'from-slate-400 to-slate-500'
                      } relative overflow-hidden`}
                    >
                      <div className="absolute inset-0 bg-black/10" />
                      <div className="absolute bottom-3 left-3">
                        <span className="px-2 py-0.5 rounded-md bg-black/30 text-white text-xs font-medium backdrop-blur-sm">
                          {a.category}
                        </span>
                      </div>
                    </div>
                    <div className="p-4">
                      <div className="flex items-start gap-3 mb-2">
                        <div
                          className={`w-10 h-10 rounded-lg bg-gradient-to-br ${
                            categoryGradients[a.category] || 'from-slate-400 to-slate-500'
                          } flex items-center justify-center shrink-0 shadow-sm`}
                        >
                          <Icon name="Bot" size={18} className="text-white" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1">
                            <h3 className="font-semibold text-slate-900 truncate text-sm">
                              {a.name}
                            </h3>
                            {a.verified && (
                              <Icon
                                name="BadgeCheck"
                                size={14}
                                className="text-blue-500 shrink-0"
                              />
                            )}
                          </div>
                          <span className="text-xs text-slate-500">
                            {a.category}
                          </span>
                        </div>
                      </div>
                      <p className="text-xs text-slate-600 line-clamp-2 mb-3">
                        {a.description}
                      </p>
                      <div className="flex items-center gap-3 text-xs text-slate-500">
                        <span className="flex items-center gap-1">
                          <Icon name="MessageCircle" size={12} />
                          {formatNumber(a.chats)}
                        </span>
                        <span className="flex items-center gap-1">
                          <Icon name="Users" size={12} />
                          {formatNumber(a.users)}
                        </span>
                        <span className="flex items-center gap-1">
                          <Icon name="Heart" size={12} />
                          {formatNumber(a.favorites)}
                        </span>
                      </div>
                    </div>
                  </motion.div>
                ))}
              </div>
              {topAssistants.length === 0 && (
                <div className="text-center py-12 text-slate-400">
                  <Icon name="SearchX" size={40} className="mx-auto mb-3 opacity-50" />
                  <p>Ничего не найдено</p>
                  <Button
                    variant="outline"
                    size="sm"
                    className="mt-3"
                    onClick={() => {
                      setSearchQuery('');
                      setActiveCategory('');
                    }}
                  >
                    Сбросить фильтры
                  </Button>
                </div>
              )}
            </div>

            {trending.length > 0 && (
              <div className="mb-12">
                <div className="flex items-center justify-between mb-6">
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">
                      В тренде
                    </h2>
                    <p className="text-sm text-slate-500 mt-1">
                      Растут быстрее всего
                    </p>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
                  {trending.map((a, idx) => (
                    <motion.div
                      key={`trend-${a.id}`}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.3, delay: idx * 0.05 }}
                      onClick={() => handleOpenAssistant(a.id)}
                      className="bg-white rounded-xl border border-slate-200 p-4 text-center hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 cursor-pointer group"
                    >
                      <div
                        className={`w-10 h-10 rounded-lg bg-gradient-to-br ${
                          categoryGradients[a.category] || 'from-slate-400 to-slate-500'
                        } mx-auto mb-2 flex items-center justify-center`}
                      >
                        <Icon name="Bot" size={18} className="text-white" />
                      </div>
                      <div className="text-sm font-semibold text-slate-900 truncate">
                        {a.name}
                      </div>
                      <div className="text-xs text-slate-500 mt-0.5 mb-2">
                        {a.category}
                      </div>
                      <div className="flex items-center justify-center gap-1">
                        <span className="text-xs text-slate-500">
                          {formatNumber(a.chats)}
                        </span>
                        <span className="text-xs text-emerald-600 font-medium">
                          ▲ {a.trend}%
                        </span>
                      </div>
                    </motion.div>
                  ))}
                </div>
              </div>
            )}

            <div className="mb-12">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">
                    Новинки
                  </h2>
                  <p className="text-sm text-slate-500 mt-1">
                    Свежие ассистенты маркетплейса
                  </p>
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {newAssistants.map((a, idx) => (
                  <motion.div
                    key={`new-${a.id}`}
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.3, delay: idx * 0.07 }}
                    onClick={() => handleOpenAssistant(a.id)}
                    className="bg-white rounded-xl border border-slate-200 p-5 hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 cursor-pointer group"
                  >
                    <div className="flex items-center gap-3 mb-3">
                      <div
                        className={`w-10 h-10 rounded-lg bg-gradient-to-br ${
                          categoryGradients[a.category] || 'from-slate-400 to-slate-500'
                        } flex items-center justify-center shrink-0`}
                      >
                        <Icon name="Bot" size={18} className="text-white" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-1">
                          <span className="text-sm font-semibold text-slate-900 truncate">
                            {a.name}
                          </span>
                          {a.verified && (
                            <Icon
                              name="BadgeCheck"
                              size={14}
                              className="text-blue-500 shrink-0"
                            />
                          )}
                        </div>
                        <span className="text-xs text-slate-500">
                          {a.category}
                        </span>
                      </div>
                    </div>
                    <p className="text-xs text-slate-600 line-clamp-2 mb-3">
                      {a.description}
                    </p>
                    <div className="flex items-center gap-2">
                      <span className="text-xs px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 font-medium">
                        {a.category}
                      </span>
                      <span className="text-xs text-slate-500">
                        {formatNumber(a.chats)} чатов
                      </span>
                    </div>
                  </motion.div>
                ))}
              </div>
            </div>

            {/* top authors removed */}

            <div className="text-center py-12">
              <div className="bg-gradient-to-br from-blue-600 to-indigo-700 rounded-2xl p-8 md:p-12 max-w-3xl mx-auto">
                <h2 className="text-2xl md:text-3xl font-bold text-white mb-3">
                  Создайте своего ассистента
                </h2>
                <p className="text-blue-100 text-sm md:text-base mb-6 max-w-md mx-auto">
                  Соберите своего ИИ-ассистента без кода в визуальном конструкторе
                </p>
                <Button
                  size="lg"
                  className="bg-white text-blue-700 hover:bg-blue-50 shadow-lg"
                  onClick={() => {
                    if (!isAuthenticated) setIsAuthOpen(true);
                    else navigate('/constructor');
                  }}
                >
                  <Icon name="Wand2" size={18} className="mr-2" />
                  Создать
                </Button>
              </div>
            </div>
          </>
        )}
      </section>

      <SiteFooter />
      <AuthModal isOpen={isAuthOpen} onClose={() => setIsAuthOpen(false)} />
    </div>
  );
};

export default Assistants;
