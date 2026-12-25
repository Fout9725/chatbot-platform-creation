import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Button } from '@/components/ui/button';
import Icon from '@/components/ui/icon';
import { useNavigate } from 'react-router-dom';
import AuthModal from '@/components/modals/AuthModal';
import ConstructorModeModal from '@/components/modals/ConstructorModeModal';
import { useAuth } from '@/contexts/AuthContext';
import { useGeoAuth } from '@/contexts/GeoAuthContext';
import { getUrl } from '@/config/api';
import MachinariumHero from '@/components/hero3d/MachinariumHero';
import AssistantsMarketplace from '@/components/assistants/AssistantsMarketplace';
import BotIslands from '@/components/landing/BotIslands';
import SiteFooter from '@/components/landing/SiteFooter';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';

const WarmHowItWorks = () => {
  const steps = [
    { number: '01', icon: 'Store', title: 'Выберите решение', desc: 'Найдите подходящего ИИ-бота в каталоге готовых решений для вашей задачи', accent: '#F59E0B' },
    { number: '02', icon: 'PlayCircle', title: 'Попробуйте бесплатно', desc: '3 дня тестирования без оплаты — убедитесь, что бот подходит вашему бизнесу', accent: '#D97706' },
    { number: '03', icon: 'MessageCircle', title: 'Подключите к мессенджеру', desc: 'Telegram, WhatsApp, VK — бот начнёт работать с вашими клиентами за 5 минут', accent: '#F97316' },
  ];
  return (
    <section className="relative py-20 md:py-28 overflow-hidden" style={{ background: 'transparent' }}>
      <div className="container mx-auto px-4 relative z-10">
        <motion.div initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.6 }} className="text-center mb-14">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full mb-5" style={{ background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.35)', backdropFilter: 'blur(20px)' }}>
            <Icon name="Workflow" size={14} className="text-amber-300" />
            <span className="text-xs uppercase tracking-widest text-amber-200">3 простых шага</span>
          </div>
          <h2 className="text-3xl md:text-5xl font-bold leading-tight" style={{ background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 100%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
            Как это работает
          </h2>
          <p className="text-slate-400 mt-3 text-sm md:text-base max-w-xl mx-auto">От идеи до работающего бота — за пару минут</p>
        </motion.div>
        <div className="relative max-w-6xl mx-auto">
          <div className="hidden md:block absolute top-1/2 left-[8%] right-[8%] h-px pointer-events-none" style={{ background: 'linear-gradient(90deg, rgba(245,158,11,0) 0%, rgba(245,158,11,0.5) 25%, rgba(217,119,6,0.6) 50%, rgba(249,115,22,0.5) 75%, rgba(249,115,22,0) 100%)', transform: 'translateY(-3rem)' }} />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 md:gap-8">
            {steps.map((s, i) => (
              <motion.div key={s.number} initial={{ opacity: 0, y: 30 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-60px' }} transition={{ duration: 0.6, delay: i * 0.15 }} className="relative group">
                <div className="relative rounded-2xl p-7 h-full transition-all duration-300 group-hover:-translate-y-1" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)', backdropFilter: 'blur(24px)', boxShadow: '0 10px 40px -10px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.06)' }}>
                  <div className="absolute inset-0 rounded-2xl opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" style={{ background: `radial-gradient(circle at 50% 0%, ${s.accent}22 0%, transparent 60%)` }} />
                  <div className="flex items-start justify-between mb-6 relative">
                    <div className="relative w-14 h-14 rounded-xl flex items-center justify-center" style={{ background: `linear-gradient(135deg, ${s.accent}33 0%, ${s.accent}11 100%)`, border: `1px solid ${s.accent}55`, boxShadow: `0 0 24px ${s.accent}33` }}>
                      <Icon name={s.icon} size={26} style={{ color: s.accent }} />
                    </div>
                    <span className="text-4xl font-bold leading-none tracking-tight" style={{ background: `linear-gradient(135deg, ${s.accent} 0%, ${s.accent}55 100%)`, WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text', opacity: 0.85 }}>{s.number}</span>
                  </div>
                  <h3 className="text-lg md:text-xl font-semibold text-white mb-2 relative">{s.title}</h3>
                  <p className="text-sm text-slate-400 leading-relaxed relative">{s.desc}</p>
                  {i < steps.length - 1 && (
                    <div className="hidden md:flex absolute top-1/2 -right-4 w-8 h-8 rounded-full items-center justify-center z-10" style={{ background: 'rgba(10,14,39,0.9)', border: '1px solid rgba(245,158,11,0.5)', backdropFilter: 'blur(20px)', transform: 'translateY(-50%)' }}>
                      <Icon name="ChevronRight" size={16} className="text-amber-300" />
                    </div>
                  )}
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};

const WarmPricing = () => {
  const navigate = useNavigate();
  const plans = [
    { name: 'Старт', price: '990', period: '₽ / мес', desc: 'Для первого знакомства и небольших задач', features: ['1 бот', 'До 1 000 сообщений', 'Базовые шаблоны', 'Поддержка по email'], accent: '#F59E0B', glow: 'rgba(245,158,11,0.35)' },
    { name: 'Бизнес', price: '2 990', period: '₽ / мес', desc: 'Полный набор для растущей компании', features: ['До 5 ботов', 'Без лимита сообщений', 'Все интеграции', 'Аналитика и A/B', 'Приоритетная поддержка'], accent: '#D97706', glow: 'rgba(217,119,6,0.45)', highlighted: true, badge: 'Популярный' },
    { name: 'Корпоратив', price: 'Индив.', period: 'тариф', desc: 'Кастомные решения и SLA для команды', features: ['Неограниченно ботов', 'Личный менеджер', 'White-label', 'API и вебхуки', 'SLA 99.9%'], accent: '#F97316', glow: 'rgba(249,115,22,0.35)' },
  ];
  return (
    <section className="relative py-20 md:py-28 overflow-hidden">
      <div className="container mx-auto px-4 relative z-10">
        <motion.div initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.6 }} className="text-center mb-14">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full mb-5" style={{ background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.35)', backdropFilter: 'blur(20px)' }}>
            <Icon name="Sparkles" size={14} className="text-amber-300" />
            <span className="text-xs uppercase tracking-widest text-amber-200">Тарифы</span>
          </div>
          <h2 className="text-3xl md:text-5xl font-bold leading-tight" style={{ background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 100%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
            Простая и понятная цена
          </h2>
          <p className="text-slate-400 mt-3 text-sm md:text-base max-w-xl mx-auto">Платите помесячно. Откажитесь в любой момент.</p>
        </motion.div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 md:gap-8 max-w-6xl mx-auto" style={{ perspective: '1400px' }}>
          {plans.map((p, i) => (
            <motion.div key={p.name} initial={{ opacity: 0, y: 60, rotateX: -10 }} whileInView={{ opacity: 1, y: 0, rotateX: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.7, delay: i * 0.15 }} className="relative group" style={{ transform: p.highlighted ? 'translateY(-24px)' : undefined, transformStyle: 'preserve-3d' }}>
              {p.badge && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 z-20 px-3 py-1 rounded-full text-xs font-semibold tracking-wide" style={{ background: 'linear-gradient(135deg, #D97706 0%, #F59E0B 100%)', color: '#fff', boxShadow: '0 6px 20px rgba(217,119,6,0.5)' }}>
                  {p.badge}
                </div>
              )}
              <div className="relative rounded-3xl p-7 md:p-8 h-full transition-all duration-500 group-hover:-translate-y-2" style={{ background: p.highlighted ? 'linear-gradient(180deg, rgba(217,119,6,0.18) 0%, rgba(245,158,11,0.08) 100%)' : 'rgba(255,255,255,0.04)', border: p.highlighted ? '1px solid rgba(217,119,6,0.4)' : '1px solid rgba(255,255,255,0.08)', backdropFilter: 'blur(28px)', boxShadow: `0 30px 60px -20px ${p.glow}, 0 10px 40px -10px rgba(0,0,0,0.6), inset 0 1px 0 rgba(255,255,255,0.08)` }}>
                <div className="absolute inset-0 rounded-3xl opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" style={{ background: `radial-gradient(circle at 50% 0%, ${p.accent}33 0%, transparent 60%)` }} />
                <div className="relative">
                  <div className="w-12 h-12 rounded-xl flex items-center justify-center mb-5" style={{ background: `linear-gradient(135deg, ${p.accent}33 0%, ${p.accent}11 100%)`, border: `1px solid ${p.accent}55`, boxShadow: `0 0 24px ${p.accent}33` }}>
                    <Icon name={p.name === 'Старт' ? 'Rocket' : p.name === 'Бизнес' ? 'Crown' : 'Building2'} size={22} style={{ color: p.accent }} />
                  </div>
                  <h3 className="text-xl font-semibold text-white mb-1">{p.name}</h3>
                  <p className="text-sm text-slate-400 mb-6">{p.desc}</p>
                  <div className="flex items-baseline gap-2 mb-6">
                    <span className="text-4xl md:text-5xl font-bold" style={{ background: `linear-gradient(135deg, #ffffff 0%, ${p.accent} 100%)`, WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>{p.price}</span>
                    <span className="text-sm text-slate-400">{p.period}</span>
                  </div>
                  <ul className="space-y-2.5 mb-8">
                    {p.features.map((f) => (
                      <li key={f} className="flex items-start gap-2.5 text-sm text-slate-300">
                        <span className="mt-0.5 w-4 h-4 rounded-full flex items-center justify-center shrink-0" style={{ background: `${p.accent}33`, border: `1px solid ${p.accent}55` }}>
                          <Icon name="Check" size={10} style={{ color: p.accent }} />
                        </span>
                        <span>{f}</span>
                      </li>
                    ))}
                  </ul>
                  <Button className="w-full h-11 text-white border-0" style={{ background: p.highlighted ? 'linear-gradient(135deg, #D97706 0%, #F59E0B 100%)' : 'rgba(255,255,255,0.06)', border: p.highlighted ? 'none' : '1px solid rgba(255,255,255,0.15)', boxShadow: p.highlighted ? '0 10px 30px -10px rgba(217,119,6,0.6)' : 'none' }}>
                    Выбрать тариф
                  </Button>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
        <div className="text-center mt-10">
          <Button variant="ghost" className="text-amber-300 hover:text-amber-200 hover:bg-amber-900/10" onClick={() => navigate('/pricing')}>
            Сравнить все тарифы <Icon name="ArrowRight" size={16} className="ml-2" />
          </Button>
        </div>
      </div>
    </section>
  );
};

const WarmFaq = () => {
  const [open, setOpen] = useState<number | null>(0);
  const faqs = [
    { q: 'Сколько стоит запустить ИИ-бота?', a: 'Тариф «Старт» — 990 ₽/мес. Первые 3 дня бесплатно. Можно отказаться в любой момент без штрафов.' },
    { q: 'Нужно ли уметь программировать?', a: 'Нет. Все боты настраиваются в визуальном конструкторе. Если хочется глубокой кастомизации — есть API и вебхуки на тарифе «Корпоратив».' },
    { q: 'В каких мессенджерах работают боты?', a: 'Telegram, WhatsApp Business, ВКонтакте и виджет на сайте. Один бот может работать сразу во всех каналах с единой базой клиентов.' },
    { q: 'Как быстро бот начнёт отвечать клиентам?', a: 'Среднее время запуска — 5 минут от регистрации до первого ответа клиенту. Готовые шаблоны не требуют сложной настройки.' },
    { q: 'Что с безопасностью и данными клиентов?', a: 'Данные хранятся в России на защищённых серверах, шифрование в покое и при передаче. Соответствие 152-ФЗ.' },
    { q: 'Можно ли перейти на другой тариф позже?', a: 'Да, вы можете повысить или понизить тариф в личном кабинете в любой момент. Перерасчёт происходит автоматически.' },
  ];
  return (
    <section className="relative py-20 md:py-28 overflow-hidden">
      <div aria-hidden className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 pointer-events-none" style={{ width: '60vmin', height: '60vmin', opacity: 0.08 }}>
        <svg viewBox="-50 -50 100 100" className="w-full h-full">
          <g fill="none" stroke="#F59E0B" strokeWidth="0.4">
            {Array.from({ length: 10 }).map((_, i) => (<circle key={i} cx="0" cy="0" r={4 + i * 4.5} strokeDasharray="2 3" />))}
            <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="60s" repeatCount="indefinite" />
          </g>
        </svg>
      </div>
      <div className="container mx-auto px-4 relative z-10">
        <motion.div initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.6 }} className="text-center mb-14">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full mb-5" style={{ background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.35)', backdropFilter: 'blur(20px)' }}>
            <Icon name="HelpCircle" size={14} className="text-amber-300" />
            <span className="text-xs uppercase tracking-widest text-amber-200">Вопросы и ответы</span>
          </div>
          <h2 className="text-3xl md:text-5xl font-bold leading-tight" style={{ background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 100%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
            Часто спрашивают
          </h2>
          <p className="text-slate-400 mt-3 text-sm md:text-base max-w-xl mx-auto">Быстрые ответы на главные вопросы о платформе</p>
        </motion.div>
        <div className="max-w-3xl mx-auto space-y-3" style={{ perspective: '1200px' }}>
          {faqs.map((item, idx) => {
            const isOpen = open === idx;
            return (
              <motion.div key={idx} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-40px' }} transition={{ duration: 0.5, delay: idx * 0.05 }} style={{ transformStyle: 'preserve-3d' }}>
                <motion.div animate={{ rotateX: isOpen ? 0 : -2, z: isOpen ? 40 : 0 }} transition={{ type: 'spring', stiffness: 200, damping: 20 }} className="relative rounded-2xl" style={{ background: isOpen ? 'linear-gradient(180deg, rgba(245,158,11,0.12) 0%, rgba(217,119,6,0.06) 100%)' : 'rgba(255,255,255,0.04)', border: isOpen ? '1px solid rgba(245,158,11,0.4)' : '1px solid rgba(255,255,255,0.08)', backdropFilter: 'blur(24px)', boxShadow: isOpen ? '0 20px 60px -20px rgba(245,158,11,0.4), inset 0 1px 0 rgba(255,255,255,0.08)' : '0 8px 30px -10px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.05)', transformStyle: 'preserve-3d' }}>
                  <button type="button" onClick={() => setOpen(isOpen ? null : idx)} className="w-full flex items-center justify-between gap-4 px-5 md:px-7 py-5 text-left" aria-expanded={isOpen}>
                    <span className="text-base md:text-lg font-medium text-white pr-2">{item.q}</span>
                    <span className="shrink-0 w-9 h-9 rounded-full flex items-center justify-center transition-transform duration-300" style={{ background: isOpen ? 'linear-gradient(135deg, #D97706 0%, #F59E0B 100%)' : 'rgba(255,255,255,0.05)', border: isOpen ? '1px solid rgba(245,158,11,0.6)' : '1px solid rgba(255,255,255,0.12)', boxShadow: isOpen ? '0 0 20px rgba(245,158,11,0.5)' : 'none', transform: isOpen ? 'rotate(45deg)' : 'rotate(0deg)' }}>
                      <Icon name="Plus" size={16} className={isOpen ? 'text-white' : 'text-slate-300'} />
                    </span>
                  </button>
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.35, ease: 'easeOut' }} style={{ overflow: 'hidden' }}>
                    <div className="px-5 md:px-7 pb-6">
                      <div className="h-px mb-4 w-full" style={{ background: 'linear-gradient(90deg, transparent 0%, rgba(245,158,11,0.5) 50%, transparent 100%)' }} />
                      <p className="text-sm md:text-base text-slate-300 leading-relaxed">{item.a}</p>
                    </div>
                  </motion.div>
                </motion.div>
              </motion.div>
            );
          })}
        </div>
      </div>
    </section>
  );
};

const WarmCta = ({ onAuthOpen }: { onAuthOpen: () => void }) => {
  const navigate = useNavigate();
  const { isAuthenticated, user } = useAuth();
  const handle = () => {
    if (!isAuthenticated) onAuthOpen();
    else if (!user?.plan || user?.plan === 'free') navigate('/pricing');
    else navigate('/constructor');
  };
  return (
    <section className="relative py-16 md:py-24">
      <div className="container mx-auto px-4">
        <motion.div initial={{ opacity: 0, y: 30 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.6 }} className="max-w-3xl mx-auto rounded-3xl p-8 md:p-12 text-center relative overflow-hidden" style={{ background: 'linear-gradient(135deg, rgba(245,158,11,0.18) 0%, rgba(217,119,6,0.10) 100%)', border: '1px solid rgba(245,158,11,0.4)', backdropFilter: 'blur(28px)', boxShadow: '0 30px 80px -20px rgba(245,158,11,0.5)' }}>
          <div aria-hidden className="absolute inset-0 pointer-events-none" style={{ background: 'radial-gradient(circle at 50% 0%, rgba(245,158,11,0.4) 0%, transparent 60%)' }} />
          <div className="relative">
            <div className="w-14 h-14 rounded-2xl mx-auto mb-5 flex items-center justify-center" style={{ background: 'linear-gradient(135deg, #F59E0B 0%, #D97706 100%)', boxShadow: '0 10px 30px -10px rgba(245,158,11,0.7)' }}>
              <Icon name="Boxes" size={26} className="text-white" />
            </div>
            <h2 className="text-2xl md:text-4xl font-bold mb-3" style={{ background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 100%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
              Не нашли подходящего бота?
            </h2>
            <p className="text-slate-300 mb-6 max-w-md mx-auto">Создайте своего ИИ-бота в визуальном конструкторе — без программирования, за несколько минут</p>
            <Button onClick={handle} size="lg" className="text-white border-0 px-8 h-12" style={{ background: 'linear-gradient(135deg, #F59E0B 0%, #D97706 100%)', boxShadow: '0 10px 30px -10px rgba(245,158,11,0.7)' }}>
              <Icon name="Compass" size={18} className="mr-2" /> Открыть конструктор
            </Button>
          </div>
        </motion.div>
      </div>
    </section>
  );
};

const Machinarium = () => {
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();
  const { user: geoUser, loading: geoLoading } = useGeoAuth();
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [isModeModalOpen] = useState(false);
  const [totalUsers, setTotalUsers] = useState(0);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/dashboard', { replace: true });
      return;
    }
    if (geoUser && !geoLoading) {
      navigate('/geo', { replace: true });
      return;
    }
  }, [isAuthenticated, geoUser, geoLoading, navigate]);

  useEffect(() => {
    (async () => {
      try {
        const r = await fetch(getUrl('28a8e1f1-0c2b-4802-8fbe-0a098fc29bec'));
        const d = await r.json();
        if (d.users) setTotalUsers(d.users.length);
      } catch (e) { console.error(e); }
    })();
  }, []);

  const handleProfileClick = () => isAuthenticated ? navigate('/dashboard') : setIsAuthOpen(true);
  const scrollToCatalog = () => navigate('/catalog');

  return (
    <div className="min-h-screen relative">
      <header className="sticky top-0 z-50" style={{ background: 'rgba(15,12,8,0.65)', backdropFilter: 'blur(30px)', borderBottom: '1px solid rgba(245,158,11,0.08)' }}>
        <div className="container mx-auto px-4 py-3.5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-xl" style={{ background: 'linear-gradient(135deg, #F59E0B 0%, #D97706 100%)', boxShadow: '0 0 20px rgba(245,158,11,0.5)' }}>
                <Icon name="Bot" className="text-white" size={22} />
              </div>
              <span className="text-lg font-bold" style={{ background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 100%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
                Машинариум
              </span>
            </div>

            <nav className="hidden md:flex items-center gap-1">
              <Button variant="ghost" size="sm" className="text-slate-200 hover:text-white hover:bg-white/10" onClick={() => navigate('/pricing')}>Тарифы</Button>
              <Button variant="ghost" size="sm" className="text-slate-200 hover:text-white hover:bg-white/10" onClick={scrollToCatalog}>Каталог</Button>
              <Button variant="ghost" size="sm" className="text-slate-200 hover:text-white hover:bg-white/10" onClick={() => navigate('/my-bots')}>Мои боты</Button>
              <Button variant="ghost" size="sm" className="text-slate-200 hover:text-white hover:bg-white/10" onClick={() => document.getElementById('assistants-section')?.scrollIntoView({ behavior: 'smooth' })}>Ассистенты</Button>
              {user?.role === 'admin' && (
                <Button variant="ghost" size="sm" className="text-slate-200 hover:text-white hover:bg-white/10" onClick={() => navigate('/admin')}>Админ</Button>
              )}
              <div className="flex items-center gap-0.5 ml-1">
                <Tooltip>
                  <TooltipTrigger asChild>
                    <button onClick={() => navigate('/automation-hub')} className="relative group w-9 h-9 flex items-center justify-center rounded-xl border border-amber-300/30 hover:border-amber-300/60 transition-all duration-200 hover:scale-105" style={{ background: 'rgba(251,191,36,0.12)', backdropFilter: 'blur(10px)' }}>
                      <Icon name="Zap" size={17} className="text-amber-300 group-hover:text-amber-200 transition-colors" />
                      <span className="absolute -top-0.5 -right-0.5 w-2 h-2 bg-amber-400 rounded-full animate-pulse" />
                    </button>
                  </TooltipTrigger>
                  <TooltipContent side="bottom" className="font-medium">Автоматизация</TooltipContent>
                </Tooltip>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <button onClick={() => navigate('/prompt-engineer')} className="relative group w-9 h-9 flex items-center justify-center rounded-xl border border-violet-300/30 hover:border-violet-300/60 transition-all duration-200 hover:scale-105" style={{ background: 'rgba(139,92,246,0.15)', backdropFilter: 'blur(10px)' }}>
                      <Icon name="Sparkles" size={17} className="text-violet-300 group-hover:text-violet-200 transition-colors" />
                    </button>
                  </TooltipTrigger>
                  <TooltipContent side="bottom" className="font-medium">Промт-помощник</TooltipContent>
                </Tooltip>
              </div>
              <Button size="sm" onClick={() => navigate('/geo')} className="ml-2 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white shadow-sm shadow-indigo-500/20 border-0">
                <Icon name="Radar" size={15} className="mr-1.5" /> GEO Factory
              </Button>
              <Button size="sm" onClick={handleProfileClick} className="ml-2 text-white border" style={{ background: isAuthenticated ? 'linear-gradient(135deg, #D97706 0%, #B45309 100%)' : 'rgba(255,255,255,0.06)', borderColor: 'rgba(255,255,255,0.15)', backdropFilter: 'blur(10px)' }}>
                <Icon name="User" size={16} className="mr-1.5" /> {isAuthenticated ? user?.name : 'Войти'}
              </Button>
            </nav>

            <div className="md:hidden flex items-center gap-2">
              <Button size="sm" onClick={handleProfileClick} className="text-white border" style={{ background: isAuthenticated ? 'linear-gradient(135deg, #D97706 0%, #B45309 100%)' : 'rgba(255,255,255,0.06)', borderColor: 'rgba(255,255,255,0.15)' }}>
                <Icon name="User" size={16} />
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setMobileMenuOpen(!mobileMenuOpen)} className="text-slate-200 hover:text-white hover:bg-white/10">
                <Icon name={mobileMenuOpen ? "X" : "Menu"} size={20} />
              </Button>
            </div>
          </div>

          {mobileMenuOpen && (
            <div className="md:hidden mt-3 pt-3 pb-1 space-y-1" style={{ borderTop: '1px solid transparent' }}>
              <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { navigate('/pricing'); setMobileMenuOpen(false); }}>
                <Icon name="CreditCard" size={16} className="mr-2" /> Тарифы
              </Button>
              <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { scrollToCatalog(); setMobileMenuOpen(false); }}>
                <Icon name="Store" size={16} className="mr-2" /> Каталог
              </Button>
              <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { navigate('/my-bots'); setMobileMenuOpen(false); }}>
                <Icon name="Folder" size={16} className="mr-2" /> Мои боты
              </Button>
              <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { document.getElementById('assistants-section')?.scrollIntoView({ behavior: 'smooth' }); setMobileMenuOpen(false); }}>
                <Icon name="Wand2" size={16} className="mr-2" /> Ассистенты
              </Button>
              <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { navigate('/prompt-engineer'); setMobileMenuOpen(false); }}>
                <Icon name="Sparkles" size={16} className="mr-2" /> Промт-Инженер
              </Button>
              <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { navigate('/docs'); setMobileMenuOpen(false); }}>
                <Icon name="BookOpen" size={16} className="mr-2" /> Документация
              </Button>
              <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { navigate('/automation-hub'); setMobileMenuOpen(false); }}>
                <Icon name="Zap" size={16} className="mr-2" /> Автоматизация
              </Button>
              <Button className="w-full justify-start bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white" onClick={() => { navigate('/geo'); setMobileMenuOpen(false); }}>
                <Icon name="Radar" size={16} className="mr-2" /> GEO Factory
              </Button>
              {user?.role === 'admin' && (
                <Button variant="ghost" className="w-full justify-start text-slate-200 hover:text-white hover:bg-white/10" onClick={() => { navigate('/admin'); setMobileMenuOpen(false); }}>
                  <Icon name="Shield" size={16} className="mr-2" /> Админ-панель
                </Button>
              )}
            </div>
          )}
        </div>
      </header>

      <MachinariumHero />

      <section className="relative py-12 md:py-16 overflow-hidden" style={{ background: 'transparent' }}>
        <div className="container mx-auto px-4 relative z-10">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-5 max-w-5xl mx-auto">
            {[
              { icon: 'Users', label: 'пользователей', value: totalUsers > 0 ? `${totalUsers.toLocaleString()}+` : '5 000+', accent: '#F59E0B' },
              { icon: 'Bot', label: 'готовых ботов', value: '85', accent: '#D97706' },
              { icon: 'Clock', label: 'бесплатно', value: '3 дня', accent: '#F97316' },
              { icon: 'Zap', label: 'до запуска', value: '5 мин', accent: '#E11D48' },
            ].map((item, idx) => (
              <div key={idx} className="relative rounded-2xl p-4 md:p-5 transition-all duration-300 hover:-translate-y-1 group" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)', backdropFilter: 'blur(24px)', boxShadow: '0 10px 40px -10px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.06)' }}>
                <div className="absolute inset-0 rounded-2xl opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" style={{ background: `radial-gradient(circle at 50% 0%, ${item.accent}22 0%, transparent 60%)` }} />
                <div className="flex items-center gap-3 relative">
                  <div className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0" style={{ background: `linear-gradient(135deg, ${item.accent}33 0%, ${item.accent}11 100%)`, border: `1px solid ${item.accent}55`, boxShadow: `0 0 18px ${item.accent}33` }}>
                    <Icon name={item.icon} size={20} style={{ color: item.accent }} />
                  </div>
                  <div className="min-w-0">
                    <div className="text-xl md:text-2xl font-bold text-white leading-none">{item.value}</div>
                    <div className="text-xs text-slate-400 mt-1 truncate">{item.label}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, margin: '-80px' }}
        transition={{ duration: 0.6 }}
        className="text-center py-6"
      >
        <Button
          size="lg"
          onClick={() => document.getElementById('assistants-section')?.scrollIntoView({ behavior: 'smooth' })}
          className="text-white border-0 px-10 h-12 text-base shadow-lg shadow-violet-600/30 hover:shadow-violet-500/50"
          style={{ background: 'linear-gradient(135deg, #A855F7 0%, #7C3AED 100%)' }}
        >
          <Icon name="Wand2" size={18} className="mr-2" />
          Исследовать ассистентов
        </Button>
      </motion.div>

      <AssistantsMarketplace />

      <BotIslands />

      <WarmHowItWorks />

      <section className="relative py-12 md:py-16" data-tour="catalog-cta">
        <div className="container mx-auto px-4 text-center">
          <motion.div initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.6 }} className="rounded-3xl p-8 md:p-12 max-w-4xl mx-auto" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)', backdropFilter: 'blur(24px)', boxShadow: '0 20px 50px -20px rgba(0,0,0,0.6), inset 0 1px 0 rgba(255,255,255,0.06)' }}>
            <div className="w-14 h-14 rounded-2xl mx-auto mb-5 flex items-center justify-center" style={{ background: 'linear-gradient(135deg, #F59E0B 0%, #D97706 100%)', boxShadow: '0 10px 30px -10px rgba(245,158,11,0.7)' }}>
              <Icon name="Grid3x3" size={26} className="text-white" />
            </div>
            <h2 className="text-3xl md:text-4xl font-bold mb-3" style={{ background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 100%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
              Откройте полный каталог решений
            </h2>
            <p className="text-slate-300 mb-6 max-w-xl mx-auto">85+ готовых ИИ-ботов для продаж, поддержки, HR, маркетинга и других задач бизнеса</p>
            <Button size="lg" onClick={() => navigate('/catalog')} className="text-white border-0 px-8 h-12" style={{ background: 'linear-gradient(135deg, #F59E0B 0%, #D97706 100%)', boxShadow: '0 10px 30px -10px rgba(245,158,11,0.7)' }}>
              <Icon name="Compass" size={18} className="mr-2" /> Исследовать Машинариум
            </Button>
          </motion.div>
        </div>
      </section>

      <section className="relative py-20 md:py-24 overflow-hidden" style={{ background: 'transparent' }}>
        <div className="container mx-auto px-4 text-center relative z-10">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full mb-5" style={{ background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.35)', backdropFilter: 'blur(20px)' }}>
            <Icon name="Plug" size={14} className="text-amber-300" />
            <span className="text-xs uppercase tracking-widest text-amber-200">Интеграции</span>
          </div>
          <h2 className="text-3xl md:text-5xl font-bold mb-10" style={{ background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 100%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
            Работает в популярных мессенджерах
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-5 max-w-4xl mx-auto">
            {[
              { name: 'Telegram', icon: 'Send', accent: '#F59E0B' },
              { name: 'WhatsApp', icon: 'Phone', accent: '#D97706' },
              { name: 'ВКонтакте', icon: 'Users', accent: '#F97316' },
              { name: 'Веб-сайт', icon: 'Globe', accent: '#E11D48' },
            ].map((item) => (
              <div key={item.name} className="relative rounded-2xl p-5 md:p-6 transition-all duration-300 hover:-translate-y-1 group" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)', backdropFilter: 'blur(24px)', boxShadow: '0 10px 40px -10px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.06)' }}>
                <div className="absolute inset-0 rounded-2xl opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" style={{ background: `radial-gradient(circle at 50% 0%, ${item.accent}22 0%, transparent 70%)` }} />
                <div className="flex flex-col items-center gap-3 relative">
                  <div className="w-14 h-14 rounded-2xl flex items-center justify-center" style={{ background: `linear-gradient(135deg, ${item.accent}33 0%, ${item.accent}11 100%)`, border: `1px solid ${item.accent}55`, boxShadow: `0 0 24px ${item.accent}33` }}>
                    <Icon name={item.icon} size={26} style={{ color: item.accent }} />
                  </div>
                  <span className="text-sm md:text-base font-medium text-white">{item.name}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <WarmPricing />
      <WarmFaq />
      <WarmCta onAuthOpen={() => setIsAuthOpen(true)} />
      <SiteFooter />
      <AuthModal isOpen={isAuthOpen} onClose={() => setIsAuthOpen(false)} />
      <ConstructorModeModal isOpen={isModeModalOpen} onClose={() => {}} />
    </div>
  );
};

export default Machinarium;
