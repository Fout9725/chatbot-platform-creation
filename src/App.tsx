
import { lazy, Suspense, useState, useCallback } from "react";
import { AnimatePresence } from "framer-motion";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import TourManager from "@/components/onboarding/TourManager";
import { ActiveBotsProvider } from "./contexts/ActiveBotsContext";
import { BotStatsProvider } from "./contexts/BotStatsContext";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import SessionExpiryNotification from "./components/SessionExpiryNotification";
import CosmicBackground from "./components/global/CosmicBackground";
import { GeoAuthProvider, useGeoAuth } from "./contexts/GeoAuthContext";
import GeoProtectedRoute from "./components/geo/GeoProtectedRoute";
import Loader from "./components/Loader";
import MachinariumSplash from "./components/splash/MachinariumSplash";

const Index = lazy(() => import("./pages/Index"));
const Catalog = lazy(() => import("./pages/Catalog"));
const Industries = lazy(() => import("./pages/Industries"));
const Faq = lazy(() => import("./pages/Faq"));
const Contacts = lazy(() => import("./pages/Contacts"));
const AuthPage = lazy(() => import("./pages/AuthPage"));
const BotShowcasePage = lazy(() => import("./pages/BotShowcasePage"));
const BotDetails = lazy(() => import("./pages/BotDetails"));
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
const Partner = lazy(() => import("./pages/Partner"));
const BotBuilder = lazy(() => import("./pages/BotBuilder"));
const Legal = lazy(() => import("./pages/Legal"));
const Terms = lazy(() => import("./pages/Terms"));
const Privacy = lazy(() => import("./pages/Privacy"));
const Oferta = lazy(() => import("./pages/Oferta"));
const Admin = lazy(() => import("./pages/Admin"));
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
const PromptEngineer = lazy(() => import("./pages/PromptEngineer"));
const ProcurementDashboard = lazy(() => import("./pages/ProcurementDashboard"));
const ProcurementCreate = lazy(() => import("./pages/ProcurementCreate"));
const ProcurementTender = lazy(() => import("./pages/ProcurementTender"));
const GeoLogin = lazy(() => import("./pages/geo/GeoLogin"));
const GeoRegister = lazy(() => import("./pages/geo/GeoRegister"));
const GeoDashboard = lazy(() => import("./pages/geo/GeoDashboard"));
const GeoStub = lazy(() => import("./pages/geo/GeoStub"));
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
const Assistants = lazy(() => import("./pages/Assistants"));
const AssistantDetail = lazy(() => import("./pages/AssistantDetail"));


const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

const AppContent = () => {
  const { isAuthenticated } = useAuth();
  const { user: geoUser, loading: geoLoading } = useGeoAuth();
  const [showSplash, setShowSplash] = useState(true);
  const isLoggedIn = isAuthenticated || (!!geoUser && !geoLoading);
  const dismissSplash = useCallback(() => setShowSplash(false), []);
  return (
    <>
      <SessionExpiryNotification />
      <TourManager />
      <div style={{ position: 'relative', zIndex: 1 }}>
      <Suspense fallback={<Loader />}>
      <Routes>
        <Route path="/" element={<Index />} />
        <Route path="/assistants" element={<Assistants />} />
        <Route path="/assistants/:id" element={<AssistantDetail />} />
        <Route path="/catalog" element={<Catalog />} />
        <Route path="/catalog/:id" element={<BotShowcasePage />} />
        <Route path="/industries" element={<Industries />} />
        <Route path="/faq" element={<Faq />} />
        <Route path="/contacts" element={<Contacts />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route path="/bot/:id" element={<BotDetails />} />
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
        <Route path="/bot-builder" element={<BotBuilder />} />
        <Route path="/legal" element={<Legal />} />
        <Route path="/terms" element={<Terms />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/oferta" element={<Oferta />} />
        <Route path="/admin" element={<AdminNew />} />
        <Route path="/admin-old" element={<Admin />} />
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
        <Route path="/prompt-engineer" element={<PromptEngineer />} />
        <Route path="/procurement" element={<ProcurementDashboard />} />
        <Route path="/procurement/create" element={<ProcurementCreate />} />
        <Route path="/procurement/:id" element={<ProcurementTender />} />

        {/* GEO Factory */}
        <Route path="/geo/login" element={<GeoLogin />} />
        <Route path="/geo/register" element={<GeoRegister />} />
        <Route path="/geo" element={<GeoProtectedRoute><GeoDashboard /></GeoProtectedRoute>} />
        <Route path="/geo/queries" element={<GeoProtectedRoute><GeoQueries /></GeoProtectedRoute>} />
        <Route path="/geo/brands" element={<GeoProtectedRoute><GeoBrands /></GeoProtectedRoute>} />
        <Route path="/geo/content" element={<GeoProtectedRoute><GeoContent /></GeoProtectedRoute>} />
        <Route path="/geo/publications" element={<GeoProtectedRoute><GeoPublications /></GeoProtectedRoute>} />
        <Route path="/geo/settings" element={<GeoProtectedRoute><GeoSettings /></GeoProtectedRoute>} />
        <Route path="/geo/guide" element={<GeoProtectedRoute><GeoGuide /></GeoProtectedRoute>} />
        <Route path="/geo/sources" element={<GeoProtectedRoute><GeoSourcesPage /></GeoProtectedRoute>} />
        <Route path="/geo/recommendations" element={<GeoProtectedRoute><GeoRecommendationsPage /></GeoProtectedRoute>} />
        <Route path="/geo/tracking" element={<GeoProtectedRoute><GeoAITracking /></GeoProtectedRoute>} />
        <Route path="/geo/pricing" element={<GeoProtectedRoute><GeoPricing /></GeoProtectedRoute>} />
        <Route path="/geo/partner" element={<GeoProtectedRoute><GeoPartner /></GeoProtectedRoute>} />

        {/* ADD ALL CUSTOM ROUTES ABOVE THE CATCH-ALL "*" ROUTE */}
        <Route path="*" element={<NotFound />} />
      </Routes>
      </Suspense>
      <AIAssistant />
      </div>
      <AnimatePresence>
        {showSplash && !isLoggedIn && !geoLoading && <MachinariumSplash onDismiss={dismissSplash} />}
      </AnimatePresence>
    </>
  );
};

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
            <CosmicBackground />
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