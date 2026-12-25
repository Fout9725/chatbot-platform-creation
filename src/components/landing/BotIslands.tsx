import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import Icon from '@/components/ui/icon';

const islands = [
  {
    title: 'Остров Продаж',
    description: 'Боты, которые продают за вас: квалификация лидов, автоворонки, бронирование встреч и приём оплаты.',
    icon: 'ShoppingBag',
    accent: '#F97316',
    glow: 'rgba(249,115,22,0.4)',
    borderColor: 'rgba(249,115,22,0.3)',
    bgGradient: 'linear-gradient(135deg, rgba(249,115,22,0.12) 0%, rgba(234,88,12,0.05) 100%)',
    hoverGlow: 'rgba(249,115,22,0.25)',
  },
  {
    title: 'Остров Поддержки',
    description: '24/7 клиентский сервис: ответы на вопросы, решение проблем, эскалация сложных запросов оператору.',
    icon: 'Headphones',
    accent: '#D97706',
    glow: 'rgba(217,119,6,0.4)',
    borderColor: 'rgba(217,119,6,0.3)',
    bgGradient: 'linear-gradient(135deg, rgba(217,119,6,0.12) 0%, rgba(180,83,9,0.05) 100%)',
    hoverGlow: 'rgba(217,119,6,0.25)',
  },
  {
    title: 'Остров HR',
    description: 'Автоматизация подбора: скрининг резюме, первичные интервью, онбординг новых сотрудников.',
    icon: 'Users',
    accent: '#E11D48',
    glow: 'rgba(225,29,72,0.4)',
    borderColor: 'rgba(225,29,72,0.3)',
    bgGradient: 'linear-gradient(135deg, rgba(225,29,72,0.12) 0%, rgba(190,18,60,0.05) 100%)',
    hoverGlow: 'rgba(225,29,72,0.25)',
  },
  {
    title: 'Остров Маркетинга',
    description: 'ИИ-маркетолог: генерация контента, анализ аудитории, персональные рекомендации и A/B-тесты.',
    icon: 'BarChart3',
    accent: '#A855F7',
    glow: 'rgba(168,85,247,0.4)',
    borderColor: 'rgba(168,85,247,0.3)',
    bgGradient: 'linear-gradient(135deg, rgba(168,85,247,0.12) 0%, rgba(147,51,234,0.05) 100%)',
    hoverGlow: 'rgba(168,85,247,0.25)',
  },
];

const BotIslands = () => {
  const navigate = useNavigate();

  return (
    <section className="relative py-20 md:py-28 overflow-hidden" style={{ background: 'transparent' }}>
      <div className="container mx-auto px-4 relative z-10">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-80px' }}
          transition={{ duration: 0.6 }}
          className="text-center mb-14"
        >
          <div
            className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full mb-5"
            style={{
              background: 'rgba(245,158,11,0.12)',
              border: '1px solid rgba(245,158,11,0.35)',
              backdropFilter: 'blur(20px)',
            }}
          >
            <Icon name="Compass" size={14} className="text-amber-300" />
            <span className="text-xs uppercase tracking-widest text-amber-200">
              Острова Машинариума
            </span>
          </div>
          <h2
            className="text-3xl md:text-5xl font-bold leading-tight"
            style={{
              background: 'linear-gradient(135deg, #FDE68A 0%, #F59E0B 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
          >
            Выберите свой остров
          </h2>
          <p className="text-slate-400 mt-3 text-sm md:text-base max-w-xl mx-auto">
            Четыре стихии интеллекта — каждый остров решает свою задачу
          </p>
        </motion.div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 md:gap-6 max-w-7xl mx-auto">
          {islands.map((island, idx) => (
            <motion.div
              key={island.title}
              initial={{ opacity: 0, y: 30 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: '-60px' }}
              transition={{ duration: 0.6, delay: idx * 0.12 }}
              className="group relative"
            >
              <div
                className="relative rounded-2xl p-6 md:p-7 h-full transition-all duration-500 group-hover:-translate-y-2 cursor-pointer"
                style={{
                  background: island.bgGradient,
                  border: `1px solid ${island.borderColor}`,
                  backdropFilter: 'blur(24px)',
                  WebkitBackdropFilter: 'blur(24px)',
                  boxShadow: '0 10px 40px -10px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.06)',
                }}
                onClick={() => navigate(`/catalog?category=${island.title.replace('Остров ', '')}`)}
              >
                <div
                  className="absolute inset-0 rounded-2xl opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none"
                  style={{
                    background: `radial-gradient(circle at 50% 0%, ${island.hoverGlow} 0%, transparent 60%)`,
                  }}
                />

                <div className="relative">
                  <div
                    className="w-14 h-14 rounded-2xl flex items-center justify-center mb-5 transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-3"
                    style={{
                      background: `linear-gradient(135deg, ${island.accent}33 0%, ${island.accent}11 100%)`,
                      border: `1px solid ${island.accent}55`,
                      boxShadow: `0 0 24px ${island.accent}33`,
                    }}
                  >
                    <Icon name={island.icon} size={26} style={{ color: island.accent }} />
                  </div>

                  <h3
                    className="text-lg md:text-xl font-semibold mb-2"
                    style={{
                      background: `linear-gradient(135deg, #ffffff 0%, ${island.accent} 100%)`,
                      WebkitBackgroundClip: 'text',
                      WebkitTextFillColor: 'transparent',
                      backgroundClip: 'text',
                    }}
                  >
                    {island.title}
                  </h3>

                  <p className="text-sm text-slate-400 leading-relaxed mb-6">
                    {island.description}
                  </p>

                  <div
                    className="inline-flex items-center gap-1.5 text-xs font-medium transition-colors"
                    style={{ color: island.accent }}
                  >
                    Исследовать
                    <Icon name="ArrowRight" size={14} />
                  </div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
};

export default BotIslands;
