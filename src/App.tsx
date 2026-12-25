import { lazy, Suspense, useState, useCallback, useMemo, useLayoutEffect, useEffect, useRef } from "react";import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import { ActiveBotsProvider } from "./contexts/ActiveBotsContext";
import { BotStatsProvider } from "./contexts/BotStatsContext";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import CookieConsent from "./components/global/CookieConsent";
import ExitIntent from "./components/global/ExitIntent";
import MachinariumSplash from "./components/splash/MachinariumSplash";
import SeoRouteSync from "./components/seo/SeoRouteSync";
import { GeoAuthProvider, useGeoAuth } from "./contexts/GeoAuthContext";
import GeoProtectedRoute from "./components/geo/GeoProtectedRoute";
import Loader from "./components/Loader";
import ErrorBoundary from "./components/ErrorBoundary";
import TesterNoticeModal from "./components/TesterNoticeModal";
import { loadCatalogBots } from "./components/marketplace/catalogStore";
const AssistantDetail = lazy(() => import("./pages/AssistantDetail"));

const Index = lazy(() => import("./pages/Index"));
const Catalog = lazy(() => import("./pages/Catalog"));
const Industries = lazy(() => import("./pages/Industries"));
const Faq = lazy(() => import("./pages/Faq"));
const Cases = lazy(() => import("./pages/Cases"));
const Status = lazy(() => import("./pages/Status"));
const About = lazy(() => import("./pages/About"));
const Contacts = lazy(() => import("./pages/Contacts"));
const AuthPage = lazy(() => import("./pages/AuthPage"));
const BotShowcasePage = lazy(() => import("./pages/BotShowcasePage"));
const BotDetails = lazy(() => import("./pages/BotDetails"));
const BotApp = lazy(() => import("./pages/BotApp"));
const Pricing = lazy(() => import("./pages/Pricing"));
const Profile = lazy(() => import("./pages/Profile"));
const Notifications = lazy(() => import("./pages/Notifications"));
const Constructor = lazy(() => import("./pages/Constructor"));
const MyBotsPage = lazy(() => import("./pages/MyBotsPage"));
const Documentation = lazy(() => import("./components/Documentation"));
const NotFound = lazy(() => import("./pages/NotFoundPage"));
const PlanSelection = lazy(() => import("./pages/PlanSelection"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const PartnerProgram = lazy(() => import("./pages/PartnerProgram"));
const Calculator = lazy(() => import("./pages/Calculator"));
const Prompts = lazy(() => import("./pages/Prompts"));
const Blog = lazy(() => import("./pages/Blog"));
const BlogPost = lazy(() => import("./pages/BlogPost"));
const IndustryLanding = lazy(() => import("./pages/IndustryLanding"));
const ComparisonPage = lazy(() => import("./pages/ComparisonPage"));
const Partner = lazy(() => import("./pages/Partner"));
const BotBuilder = lazy(() => import("./pages/BotBuilder"));
const AssistantBuilder = lazy(() => import("./pages/AssistantBuilder"));
const ResearchAssistant = lazy(() => import("./pages/ResearchAssistant"));
const Legal = lazy(() => import("./pages/Legal"));
const Terms = lazy(() => import("./pages/Terms"));
const Privacy = lazy(() => import("./pages/Privacy"));
const Oferta = lazy(() => import("./pages/Oferta"));
const AdminNew = lazy(() => import("./pages/AdminNew"));
const AIAssistant = lazy(() => import("./components/AIAssistant"));
const OfferConstructor = lazy(() => import("./pages/OfferConstructor"));
const PollWorkerTrigger = lazy(() => import("./pages/PollWorkerTrigger"));
const PollCronSetup = lazy(() => import("./pages/PollCronSetup"));
const InstagramAutomation = lazy(() => import("./components/InstagramAutomation"));
const AutomationHub = lazy(() => import("./pages/AutomationHub"));
const TelegramAutomation = lazy(() => import("./components/TelegramAutomation"));
const YouTubeAutomation = lazy(() => import("./components/YouTubeAutomation"));
const VKAutomation = lazy(() => import("./components/VKAutomation"));
const TikTokAutomation = lazy(() => import("./components/TikTokAutomation"));
const Img2ImgEditor = lazy(() => import("./pages/Img2ImgEditor"));
const Reels = lazy(() => import("./pages/Reels"));
const PromptEngineer = lazy(() => import("./pages/PromptEngineer"));
const ReturnPolicy = lazy(() => import("./pages/ReturnPolicy"));
const Security = lazy(() => import("./pages/Security"));
const GeoLogin = lazy(() => import("./pages/geo/GeoLogin"));
const GeoRegister = lazy(() => import("./pages/geo/GeoRegister"));
const GeoHome = lazy(() => import("./pages/geo/GeoHome"));
const GeoBrands = lazy(() => import("./pages/geo/GeoBrands"));
const GeoQueries = lazy(() => import("./pages/geo/GeoQueries"));
const GeoContent = lazy(() => import("./pages/geo/GeoContent"));
const GeoPublications = lazy(() => import("./pages/geo/GeoPublications"));
const GeoSettings = lazy(() => import("./pages/geo/GeoSettings"));
const GeoGuide = lazy(() => import("./pages/geo/GeoGuide"));
const GeoSourcesPage = lazy(() => import("./pages/geo/GeoSourcesPage"));
const GeoRecommendationsPage = lazy(() => import("./pages/geo/GeoRecommendationsPage"));
const GeoAITracking = lazy(() => import("./pages/geo/GeoAITracking"));
const GeoPricing = lazy(() => import("./pages/geo/GeoPricing"));
const GeoPartner = lazy(() => import("./pages/geo/GeoPartner"));
const GeoSchemaTools = lazy(() => import("./pages/geo/GeoSchemaTools"));
const GeoRobotsTools = lazy(() => import("./pages/geo/GeoRobotsTools"));
const GeoLlmstxtTools = lazy(() => import("./pages/geo/GeoLlmstxtTools"));
const GeoPlatformsTools = lazy(() => import("./pages/geo/GeoPlatformsTools"));
const GeoScorerTools = lazy(() => import("./pages/geo/GeoScorerTools"));
const GeoDomainAuthority = lazy(() => import("./pages/geo/GeoDomainAuthority"));
const Assistants = lazy(() => import("./pages/Assistants"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

const VideoBackground = () => {
  const location = useLocation();
  const hidden = ['/login', '/register', '/geo/login', '/geo/register'].includes(location.pathname) || !!window.__PRERENDER__;
  const [playing, setPlaying] = useState(false);
  const videoElRef = useRef<HTMLVideoElement | null>(null);
  const videoRef = useCallback((el: HTMLVideoElement | null) => {
    videoElRef.current = el;
    if (el) {
      // Safari/iOS: muted + playsInline must be set as properties before play().
      el.muted = true;
      el.defaultMuted = true;
      el.playsInline = true;
      el.playbackRate = 0.5;
    }
  }, []);
  const handlePlaying = useCallback(() => setPlaying(true), []);
  const handlePause = useCallback(() => setPlaying(false), []);

  useEffect(() => {
    if (hidden) return;
    const el = videoElRef.current;
    if (!el) return;
    let cancelled = false;
    const removeInteractionListeners = () => {
      window.removeEventListener('pointerdown', resume);
      window.removeEventListener('touchstart', resume);
      window.removeEventListener('keydown', resume);
    };
    const resume = () => {
      removeInteractionListeners();
      el.play().catch(() => {});
    };
    const tryPlay = () => {
      if (cancelled) return;
      el.muted = true;
      const p = el.play();
      if (p && typeof p.catch === 'function') {
        p.catch(() => {
          if (cancelled) return;
          // Autoplay can be blocked (mobile low-power mode, data saver).
          // Start on the first user interaction instead of staying paused.
          window.addEventListener('pointerdown', resume, { once: true });
          window.addEventListener('touchstart', resume, { once: true });
          window.addEventListener('keydown', resume, { once: true });
        });
      }
    };
    tryPlay();
    const onVisible = () => {
      if (document.visibilityState === 'visible' && el.paused) tryPlay();
    };
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      cancelled = true;
      document.removeEventListener('visibilitychange', onVisible);
      removeInteractionListeners();
    };
  }, [hidden]);

  if (hidden) return null;
  return (
    <div className="fixed inset-0 w-full h-full z-0 pointer-events-none">
      <div className={`absolute inset-0 bg-gradient-to-br from-indigo-50/80 via-white/60 to-blue-50/80 transition-opacity duration-700 ${playing ? 'opacity-0' : 'opacity-100'}`} />
      <video ref={videoRef} autoPlay muted loop playsInline preload="auto" onPlaying={handlePlaying} onPause={handlePause}
        className={`w-full h-full object-cover transition-opacity duration-700 ${playing ? 'opacity-100' : 'opacity-0'}`}
        style={{ filter: 'saturate(0.6) brightness(0.85)' }}
      >
        <source src="/video/hero-bg.mp4" type="video/mp4" />
      </video>
      <div className="absolute inset-0 bg-gradient-to-b from-background/10 via-background/5 to-background/30" />
    </div>
  );
};

const GATE_KEY = 'machinarium_gate_seen';
const GATE_TTL_DAYS = 30;

/** ТЗ 4.9: показывать гейт только если: не видели 30 дней, не из поиска, без UTM. */
function gateShouldShow(): boolean {
  try {
    const ts = Number(localStorage.getItem(GATE_KEY));
    if (ts && Date.now() - ts < GATE_TTL_DAYS * 86400000) return false;
    const ref = document.referrer || '';
    if (ref && /(google\.|yandex\.|bing\.|duckduckgo|go\.mail\.ru|yahoo\.)/i.test(ref)) return false;
    if (/[?&]utm_/.test(window.location.search)) return false;
  } catch (e) {
    /* ignore */
  }
  return true;
}

const AppContent = () => {
  const location = useLocation();
  const { isAuthenticated, user, ackTesterNotice } = useAuth();
  const { user: geoUser } = useGeoAuth();
  // ТЗ 4.9: гейт «Машинариум» — не чаще раза в 30 дней (localStorage),
  // посетители из поиска/с UTM видят хиро сразу.
  const [dismissed, setDismissed] = useState(() =>
    sessionStorage.getItem('splash_dismissed') === '1' || !gateShouldShow()
  );
  const showSplash = useMemo(() => {
    if (window.__PRERENDER__) return false;
    if (isAuthenticated || geoUser) return false;
    if (dismissed) return false;
    if (location.pathname !== "/") return false;
    return true;
  }, [isAuthenticated, geoUser, dismissed, location.pathname]);
  const handleDismissSplash = () => {
    setDismissed(true);
    try {
      sessionStorage.setItem('splash_dismissed', '1');
      localStorage.setItem('machinarium_gate_seen', String(Date.now()));
    } catch (e) {}
  };
  // Подтягиваем актуальный каталог из API при старте (fallback — mockBots.ts,
  // который генерируется scripts/gen_mock_bots.py и используется пререндером).
  useEffect(() => {
    if (!window.__PRERENDER__) loadCatalogBots().catch(() => {});
  }, []);
  useLayoutEffect(() => {
    const resetScroll = () => {
      if (window.scrollY !== 0 || document.documentElement.scrollTop !== 0) {
        window.scrollTo(0, 0);
        document.documentElement.scrollTop = 0;
        document.body.scrollTop = 0;
      }
    };
    resetScroll();
    (document.activeElement as HTMLElement)?.blur();
    requestAnimationFrame(() => {
      resetScroll();
      setTimeout(resetScroll, 100);
    });
  }, [location.pathname]);
  return (
    <>
      {showSplash && <MachinariumSplash onDismiss={handleDismissSplash} />}
      {isAuthenticated && user?.testerNotice && (
        <TesterNoticeModal open onClose={ackTesterNotice} />
      )}
      <ExitIntent />
      <VideoBackground />
      <div style={{ position: 'relative', zIndex: 1 }}>
      <ErrorBoundary>
      <Suspense fallback={<Loader />}>
      <Routes>
        <Route path="/" element={<Index />} />
        <Route path="/assistants" element={<Assistants />} />
        <Route path="/assistants/:id" element={<AssistantDetail />} />
        <Route path="/catalog" element={<Catalog />} />
        <Route path="/catalog/:id" element={<BotShowcasePage />} />
        <Route path="/industries" element={<Industries />} />
        <Route path="/faq" element={<Faq />} />
        <Route path="/cases" element={<Cases />} />
<Route path="/status" element={<Status />} />
        <Route path="/about" element={<About />} />
        <Route path="/contacts" element={<Contacts />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route path="/bot/:id" element={<BotDetails />} />
        <Route path="/bot-app" element={<BotApp />} />
        <Route path="/bot-app/:id" element={<BotApp />} />
        <Route path="/bot-app/:id/:token" element={<BotApp />} />
        <Route path="/pricing" element={<Pricing />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/constructor" element={<Constructor />} />
        <Route path="/my-bots" element={<MyBotsPage />} />
        <Route path="/docs" element={<Documentation />} />
        <Route path="/plan-selection" element={<PlanSelection />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/partner-program" element={<PartnerProgram />} />
        <Route path="/partner" element={<Partner />} />
        <Route path="/calculator" element={<Calculator />} />
        <Route path="/prompts" element={<Prompts />} />
        <Route path="/blog" element={<Blog />} />
        <Route path="/blog/:slug" element={<BlogPost />} />
        <Route path="/industries/:slug" element={<IndustryLanding />} />
        <Route path="/compare/:slug" element={<ComparisonPage />} />
        <Route path="/bot-builder" element={<BotBuilder />} />
        <Route path="/assistant-builder" element={<AssistantBuilder />} />
        <Route path="/research" element={<ResearchAssistant />} />
        <Route path="/legal" element={<Legal />} />
        <Route path="/terms" element={<Terms />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/oferta" element={<Oferta />} />
        <Route path="/return-policy" element={<ReturnPolicy />} />
        <Route path="/security" element={<Security />} />
        <Route path="/admin" element={<AdminNew />} />
        {/* /admin-old удалён (аудит 05.12.2026): legacy-роут отдавал 200 с
            index,follow — теперь путь уходит в 404 */}
        <Route path="/offer-constructor" element={<OfferConstructor />} />
        <Route path="/poll-worker" element={<PollWorkerTrigger />} />
        <Route path="/poll-cron-setup" element={<PollCronSetup />} />
        <Route path="/automation-hub" element={<AutomationHub />} />
        <Route path="/instagram-automation" element={<InstagramAutomation />} />
        <Route path="/telegram-automation" element={<TelegramAutomation />} />
        <Route path="/youtube-automation" element={<YouTubeAutomation />} />
        <Route path="/vk-automation" element={<VKAutomation />} />
        <Route path="/tiktok-automation" element={<TikTokAutomation />} />
        <Route path="/img2img" element={<Img2ImgEditor />} />
        <Route path="/reels" element={<Reels />} />
        <Route path="/prompt-engineer" element={<PromptEngineer />} />

        {/* GEO Factory */}
        <Route path="/geo/login" element={<GeoLogin />} />
        <Route path="/geo/register" element={<GeoRegister />} />
        <Route path="/geo" element={<GeoHome />} />
        <Route path="/geo/pricing" element={<GeoPricing />} />
        <Route path="/geo/guide" element={<GeoGuide />} />
        <Route path="/geo/queries" element={<GeoProtectedRoute><GeoQueries /></GeoProtectedRoute>} />
        <Route path="/geo/brands" element={<GeoProtectedRoute><GeoBrands /></GeoProtectedRoute>} />
        <Route path="/geo/content" element={<GeoProtectedRoute><GeoContent /></GeoProtectedRoute>} />
        <Route path="/geo/publications" element={<GeoProtectedRoute><GeoPublications /></GeoProtectedRoute>} />
        <Route path="/geo/settings" element={<GeoProtectedRoute><GeoSettings /></GeoProtectedRoute>} />
        <Route path="/geo/sources" element={<GeoProtectedRoute><GeoSourcesPage /></GeoProtectedRoute>} />
        <Route path="/geo/recommendations" element={<GeoProtectedRoute><GeoRecommendationsPage /></GeoProtectedRoute>} />
        <Route path="/geo/tracking" element={<GeoProtectedRoute><GeoAITracking /></GeoProtectedRoute>} />
        <Route path="/geo/partner" element={<GeoProtectedRoute><GeoPartner /></GeoProtectedRoute>} />
        <Route path="/geo/schema" element={<GeoProtectedRoute><GeoSchemaTools /></GeoProtectedRoute>} />
        <Route path="/geo/robots" element={<GeoProtectedRoute><GeoRobotsTools /></GeoProtectedRoute>} />
        <Route path="/geo/llmstxt" element={<GeoProtectedRoute><GeoLlmstxtTools /></GeoProtectedRoute>} />
        <Route path="/geo/platforms" element={<GeoProtectedRoute><GeoPlatformsTools /></GeoProtectedRoute>} />
        <Route path="/geo/scorer" element={<GeoProtectedRoute><GeoScorerTools /></GeoProtectedRoute>} />
        <Route path="/geo/authority" element={<GeoProtectedRoute><GeoDomainAuthority /></GeoProtectedRoute>} />

        <Route path="*" element={<NotFound />} />
      </Routes>
      </Suspense>
      <SeoRouteSync />
      {!window.__PRERENDER__ && <AIAssistant />}
      {!window.__PRERENDER__ && <CookieConsent />}
      </ErrorBoundary>
      </div>
    </>
  );
};

history.scrollRestoration = 'manual';

const App = () => {
  return (
  <QueryClientProvider client={queryClient}>
    <AuthProvider>
     <GeoAuthProvider>
      <ActiveBotsProvider>
        <BotStatsProvider>
          <TooltipProvider>
            <Toaster />
            <Sonner />
            <BrowserRouter>
              <AppContent />
            </BrowserRouter>
          </TooltipProvider>
        </BotStatsProvider>
      </ActiveBotsProvider>
     </GeoAuthProvider>
    </AuthProvider>
  </QueryClientProvider>
  );
};

export default App;
