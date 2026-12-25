import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import Icon from '@/components/ui/icon';

export default function MachinariumHero() {
  return (
    <section
      className="relative w-full overflow-hidden"
      style={{ minHeight: '92vh', background: 'transparent' }}
    >
      <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
        <div className="relative w-[80vmin] h-[80vmin]">
          <svg viewBox="-50 -50 100 100" className="w-full h-full opacity-20">
            <defs>
              <radialGradient id="portalGlow" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor="#F59E0B" stopOpacity="0.3" />
                <stop offset="50%" stopColor="#D97706" stopOpacity="0.1" />
                <stop offset="100%" stopColor="#B45309" stopOpacity="0" />
              </radialGradient>
            </defs>
            <circle cx="0" cy="0" r="42" fill="url(#portalGlow)" />
            <g fill="none" stroke="#F59E0B" strokeWidth="0.4" opacity={0.6}>
              <ellipse cx="0" cy="0" rx="44" ry="12" />
              <ellipse cx="0" cy="0" rx="44" ry="12" transform="rotate(60)" />
              <ellipse cx="0" cy="0" rx="44" ry="12" transform="rotate(120)" />
              <animateTransform
                attributeName="transform"
                type="rotate"
                from="0"
                to="360"
                dur="40s"
                repeatCount="indefinite"
              />
            </g>
            <g fill="none" stroke="#FBBF24" strokeWidth="0.3" opacity={0.4}>
              <ellipse cx="0" cy="0" rx="36" ry="10" />
              <ellipse cx="0" cy="0" rx="36" ry="10" transform="rotate(90)" />
              <animateTransform
                attributeName="transform"
                type="rotate"
                from="360"
                to="0"
                dur="30s"
                repeatCount="indefinite"
              />
            </g>
          </svg>
        </div>
      </div>

      <div className="absolute inset-0 flex items-center justify-center px-4 pt-16">
        <div className="max-w-4xl text-center relative z-10">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full mb-6"
            style={{
              background: 'rgba(245,158,11,0.12)',
              border: '1px solid rgba(245,158,11,0.35)',
              backdropFilter: 'blur(20px)',
            }}
          >
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-amber-500" />
            </span>
            <span className="text-xs uppercase tracking-widest text-amber-200">
              Портал ИИ-ботов
            </span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.2 }}
            className="text-4xl md:text-6xl lg:text-7xl font-bold leading-tight mb-4"
            style={{
              background: 'linear-gradient(135deg, #ffffff 0%, #FDE68A 50%, #F59E0B 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
          >
            Добро пожаловать<br />в Машинариум
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.4 }}
            className="text-base md:text-lg text-amber-100/80 max-w-2xl mx-auto mb-4"
          >
            Магическая мастерская, где рождаются умные машины.
          </motion.p>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.45 }}
            className="text-sm md:text-base text-slate-300/70 max-w-2xl mx-auto mb-10"
          >
            Аренда и создание ИИ-ботов для Telegram, WhatsApp и VK. Автоматизируйте продажи,
            поддержку и маркетинг — без программистов.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.55 }}
            className="flex flex-col sm:flex-row items-center justify-center gap-3"
          >
            <Link to="/catalog">
              <Button
                size="lg"
                className="text-white border-0 px-8 h-12 shadow-lg shadow-amber-600/40 hover:shadow-amber-500/60 transition-shadow"
                style={{
                  background: 'linear-gradient(135deg, #F59E0B 0%, #D97706 100%)',
                }}
              >
                <Icon name="Compass" size={18} className="mr-2" />
                Войти в портал
              </Button>
            </Link>
            <Link to="/bot-builder">
              <Button
                size="lg"
                variant="ghost"
                className="text-white h-12 px-8"
                style={{
                  background: 'rgba(255,255,255,0.05)',
                  border: '1px solid rgba(245,158,11,0.25)',
                  backdropFilter: 'blur(20px)',
                }}
              >
                Создать своего бота
                <Icon name="ArrowRight" size={18} className="ml-2" />
              </Button>
            </Link>
          </motion.div>

          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 1, delay: 0.9 }}
            className="mt-14 flex items-center justify-center gap-6 text-amber-300/60 text-xs flex-wrap"
          >
            <span className="inline-flex items-center gap-1.5">
              <Icon name="Zap" size={14} className="text-amber-400" />
              Запуск за 5 минут
            </span>
            <span className="w-px h-3 bg-amber-700/50" />
            <span className="inline-flex items-center gap-1.5">
              <Icon name="Shield" size={14} className="text-amber-400" />
              Без программистов
            </span>
            <span className="w-px h-3 bg-amber-700/50 hidden sm:block" />
            <span className="hidden sm:inline-flex items-center gap-1.5">
              <Icon name="MessageCircle" size={14} className="text-amber-400" />
              Telegram · WhatsApp · VK
            </span>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
