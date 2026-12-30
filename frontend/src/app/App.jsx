/** Routes of the site; the larger pages are loaded when they are opened. */
import { lazy, Suspense, useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useSearchParams } from "react-router";
import { MotionConfig } from "motion/react";
import { TooltipProvider } from "../components/ui/Tooltip.jsx";
import LoginPage from "../features/auth/LoginPage.jsx";
import ContactPage from "../features/landing/ContactPage.jsx";
import LandingPage from "../features/landing/LandingPage.jsx";
import { AuthProvider, useAuth } from "../hooks/useAuth.jsx";
import NotFound from "./NotFound.jsx";
import SiteLayout from "./SiteLayout.jsx";

const AppLayout = lazy(() => import("./AppLayout.jsx"));
const ChatRoute = lazy(() => import("../features/chat/ChatRoute.jsx"));
const SourcesPage = lazy(() => import("../features/sources/SourcesPage.jsx"));
const ResultsPage = lazy(() => import("../features/results/ResultsPage.jsx"));
const MetricsPage = lazy(() => import("../features/metrics/MetricsPage.jsx"));
const AdminPage = lazy(() => import("../features/admin/AdminPage.jsx"));
const AccountPage = lazy(() => import("../features/account/AccountPage.jsx"));

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <AuthProvider>
        <TooltipProvider delayDuration={300}>
          <BrowserRouter>
            <ScrollToTop />
            <AppRoutes />
          </BrowserRouter>
        </TooltipProvider>
      </AuthProvider>
    </MotionConfig>
  );
}

function ScrollToTop() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) window.scrollTo(0, 0);
  }, [pathname, hash]);
  return null;
}

function AppRoutes() {
  const auth = useAuth();
  if (!auth.ready) return null;
  return (
    <Suspense fallback={null}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/compare" element={<Navigate to="/results?tab=runs" replace />} />
        <Route path="/login" element={<LoginRoute />} />
        <Route element={<SiteLayout />}>
          <Route path="/sources" element={<SourcesPage />} />
          <Route path="/results" element={<ResultsPage />} />
        </Route>
        <Route element={<AppLayout />}>
          <Route path="/chat/:id?" element={<ChatRoute />} />
          <Route path="/ops" element={<MetricsPage />} />
          <Route
            path="/account"
            element={auth.accounts ? <AccountPage /> : <Navigate to="/chat" replace />}
          />
          <Route
            path="/admin"
            element={auth.user?.role === "admin" ? <AdminPage /> : <Navigate to="/chat" replace />}
          />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}

// Only an address of this site may follow the sign-in.
const LOCAL_PATH = /^\/(?!\/)[\w/-]*$/;

function LoginRoute() {
  const auth = useAuth();
  const [params] = useSearchParams();
  const next = params.get("next");
  if (!auth.accounts) return <Navigate to="/chat" replace />;
  if (auth.user) return <Navigate to={next && LOCAL_PATH.test(next) ? next : "/chat"} replace />;
  return <LoginPage />;
}
