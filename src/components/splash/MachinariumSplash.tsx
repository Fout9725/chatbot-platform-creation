import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import Icon from "@/components/ui/icon";

const directions = [
  {
    id: "platform",
    title: "Платформа",
    description: "Конструктор ИИ-ботов для бизнеса: чат-боты, автоворонки, приём оплаты",
    icon: "Bot",
    route: "/",
    gradient: "linear-gradient(135deg, #F59E0B 0%, #D97706 100%)",
    shadow: "rgba(245,158,11,0.5)",
  },
  {
    id: "geo",
    title: "GEO-factory",
    description: "SEO/GEO-фабрика: управление брендами, семантикой, контентом и публикациями",
    icon: "Globe",
    route: "/geo",
    gradient: "linear-gradient(135deg, #06B6D4 0%, #0891B2 100%)",
    shadow: "rgba(6,182,212,0.5)",
  },
  {
    id: "automation",
    title: "Автоматизация",
    description: "Управление соцсетями: Telegram, VK, Instagram, YouTube, TikTok",
    icon: "Zap",
    route: "/automation-hub",
    gradient: "linear-gradient(135deg, #A855F7 0%, #7C3AED 100%)",
    shadow: "rgba(168,85,247,0.5)",
  },
  {
    id: "assistants",
    title: "Ассистенты",
    description: "Маркетплейс ИИ-ассистентов: 18+ готовых решений для бизнеса и творчества",
    icon: "Wand2",
    route: "/assistants",
    gradient: "linear-gradient(135deg, #8B5CF6 0%, #6D28D9 100%)",
    shadow: "rgba(139,92,246,0.5)",
  },
];

const MachinariumSplash = ({ onDismiss }: { onDismiss: () => void }) => {
  const [step, setStep] = useState<"portal" | "directions">("portal");
  const navigate = useNavigate();

  const handleEnterPortal = () => {
    setStep("directions");
  };

  const handleSelect = (route: string) => {
    onDismiss();
    navigate(route);
  };

  return (
    <motion.div
      initial={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.6 }}
      className="fixed inset-0 z-[9999] flex items-center justify-center"
      style={{ background: "#0a0e27" }}
    >
      <AnimatePresence mode="wait">
        {step === "portal" ? (
          <motion.div
            key="portal"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0, scale: 1.1 }}
            transition={{ duration: 0.5 }}
            className="absolute inset-0 flex items-center justify-center"
          >
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
              <div className="relative w-[80vmin] h-[80vmin]">
                <svg viewBox="-50 -50 100 100" className="w-full h-full opacity-20">
                  <defs>
                    <radialGradient id="splashGlow" cx="50%" cy="50%" r="50%">
                      <stop offset="0%" stopColor="#F59E0B" stopOpacity="0.3" />
                      <stop offset="50%" stopColor="#D97706" stopOpacity="0.1" />
                      <stop offset="100%" stopColor="#B45309" stopOpacity="0" />
                    </radialGradient>
                  </defs>
                  <circle cx="0" cy="0" r="42" fill="url(#splashGlow)" />
                  <g fill="none" stroke="#F59E0B" strokeWidth="0.4" opacity={0.6}>
                    <ellipse cx="0" cy="0" rx="44" ry="12" />
                    <ellipse cx="0" cy="0" rx="44" ry="12" transform="rotate(60)" />
                    <ellipse cx="0" cy="0" rx="44" ry="12" transform="rotate(120)" />
                    <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="40s" repeatCount="indefinite" />
                  </g>
                </svg>
              </div>
            </div>

            <motion.div
              initial={{ opacity: 0, y: 30 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.8, delay: 0.2 }}
              className="relative z-10 text-center px-4 max-w-lg"
            >
              <div
                className="w-16 h-16 rounded-2xl mx-auto mb-6 flex items-center justify-center"
                style={{
                  background: "linear-gradient(135deg, #F59E0B 0%, #D97706 100%)",
                  boxShadow: "0 0 40px rgba(245,158,11,0.5)",
                }}
              >
                <Icon name="Bot" className="text-white" size={30} />
              </div>
              <h1
                className="text-4xl md:text-5xl font-bold mb-2"
                style={{
                  background: "linear-gradient(135deg, #ffffff 0%, #FDE68A 50%, #F59E0B 100%)",
                  WebkitBackgroundClip: "text",
                  WebkitTextFillColor: "transparent",
                  backgroundClip: "text",
                }}
              >
                Машинариум
              </h1>
              <p className="text-amber-100/60 text-base md:text-lg mb-3">
                Выберите направление
              </p>
              <p className="text-amber-100/80 text-base mb-2">
                Платформа ИИ-ботов, ассистентов и автоматизации
              </p>
              <p className="text-slate-400 text-sm mb-8">
                Куда отправимся?
              </p>
              <Button
                size="lg"
                onClick={handleEnterPortal}
                className="text-white border-0 px-10 h-12 text-base shadow-lg shadow-amber-600/40 hover:shadow-amber-500/60"
                style={{
                  background: "linear-gradient(135deg, #F59E0B 0%, #D97706 100%)",
                }}
              >
                <Icon name="Compass" size={18} className="mr-2" />
                Войти в портал
              </Button>
            </motion.div>
          </motion.div>
        ) : (
          <motion.div
            key="directions"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.5 }}
            className="absolute inset-0 flex items-center justify-center p-4"
          >
            <div className="max-w-4xl w-full">
              <motion.div
                initial={{ opacity: 0, y: -20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.1, duration: 0.5 }}
                className="text-center mb-10"
              >
                  <h2
                    className="text-3xl md:text-4xl font-bold mb-3"
                    style={{
                      background: "linear-gradient(135deg, #ffffff 0%, #FDE68A 50%, #F59E0B 100%)",
                      WebkitBackgroundClip: "text",
                      WebkitTextFillColor: "transparent",
                      backgroundClip: "text",
                    }}
                  >
                    Все направления
                  </h2>
                  <p className="text-slate-400 text-sm">
                    Выберите раздел
                  </p>
              </motion.div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 md:gap-6">
                {directions.map((dir, idx) => (
                  <motion.div
                    key={dir.id}
                    initial={{ opacity: 0, y: 30 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.2 + idx * 0.12, duration: 0.5 }}
                    className="group cursor-pointer"
                    onClick={() => handleSelect(dir.route)}
                  >
                    <div
                      className="relative rounded-2xl p-6 md:p-7 h-full transition-all duration-500 group-hover:-translate-y-2"
                      style={{
                        background: `linear-gradient(135deg, rgba(255,255,255,0.06) 0%, rgba(255,255,255,0.02) 100%)`,
                        border: "1px solid rgba(255,255,255,0.08)",
                        backdropFilter: "blur(24px)",
                        WebkitBackdropFilter: "blur(24px)",
                        boxShadow: "0 10px 40px -10px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.06)",
                      }}
                    >
                      <div
                        className="absolute inset-0 rounded-2xl opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none"
                        style={{
                          background: `radial-gradient(circle at 50% 0%, ${dir.shadow.replace("0.5", "0.15")} 0%, transparent 60%)`,
                        }}
                      />

                      <div className="relative">
                        <div
                          className="w-14 h-14 rounded-2xl flex items-center justify-center mb-5 transition-transform duration-300 group-hover:scale-110"
                          style={{
                            background: `${dir.shadow.replace("0.5", "0.15")}`,
                            border: `1px solid ${dir.shadow.replace("0.5", "0.3")}`,
                            boxShadow: `0 0 24px ${dir.shadow.replace("0.5", "0.15")}`,
                          }}
                        >
                          <Icon name={dir.icon} size={26} style={{ color: dir.gradient.includes("F59E") ? "#F59E0B" : dir.gradient.includes("06B6") ? "#06B6D4" : dir.gradient.includes("A855") ? "#A855F7" : "#8B5CF6" }} />
                        </div>

                        <h3 className="text-lg md:text-xl font-semibold mb-2 text-white">
                          {dir.title}
                        </h3>

                        <p className="text-sm text-slate-400 leading-relaxed mb-6">
                          {dir.description}
                        </p>

                        <Button
                          size="sm"
                          className="text-white border-0 shadow-lg transition-all duration-300 group-hover:shadow-xl"
                          style={{
                            background: dir.gradient,
                            boxShadow: `${dir.shadow} 0 4px 14px`,
                          }}
                        >
                          <Icon name="ArrowRight" size={16} className="mr-1.5" />
                          Перейти
                        </Button>
                      </div>
                    </div>
                  </motion.div>
                ))}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};

export default MachinariumSplash;
