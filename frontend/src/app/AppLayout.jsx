/** The frame of the pages that need a sign-in: header, list of chats and access code form. */
import { Menu, Plus } from "lucide-react";
import { Suspense, useEffect, useState } from "react";
import { matchPath, Navigate, Outlet, useLocation, useNavigate } from "react-router";
import { fetchStats, NeedCode } from "../api/index.js";
import { Alert } from "../components/ui/Alert.jsx";
import { Button } from "../components/ui/Button.jsx";
import { Dialog } from "../components/ui/Dialog.jsx";
import AccessCodeForm from "../features/auth/AccessCodeForm.jsx";
import { AccessProvider, useAccess } from "../hooks/useAccess.jsx";
import { useAuth } from "../hooks/useAuth.jsx";
import { useChats } from "../hooks/useChats.js";
import { useLlmAwake } from "../hooks/useLlmAwake.js";
import SiteHeader from "./SiteHeader.jsx";
import Sidebar from "./Sidebar.jsx";

export default function AppLayout() {
  const auth = useAuth();
  const location = useLocation();
  if (auth.accounts && !auth.user)
    return <Navigate to={`/login?next=${encodeURIComponent(location.pathname)}`} replace />;
  return (
    <AccessProvider>
      <Shell />
    </AccessProvider>
  );
}

function Shell() {
  const auth = useAuth();
  const access = useAccess();
  const location = useLocation();
  const navigate = useNavigate();
  const store = useChats(auth.user);
  const llmAwake = useLlmAwake();
  const [stats, setStats] = useState(null);
  const [statsError, setStatsError] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const openId = matchPath("/chat/:id", location.pathname)?.params.id ?? null;

  useEffect(() => {
    fetchStats()
      .then((reply) => {
        setStats(reply);
        setStatsError("");
      })
      .catch((error) =>
        error instanceof NeedCode ? access.unauthorized() : setStatsError(error.message),
      );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only a new code needs another request
  }, [access.codeNumber]);

  // eslint-disable-next-line react-hooks/set-state-in-effect -- a new page closes the menu
  useEffect(() => setMenuOpen(false), [location.key]);

  useEffect(() => {
    function onKey(event) {
      const command = event.metaKey || event.ctrlKey;
      if (command && event.shiftKey && event.key.toLowerCase() === "o") {
        event.preventDefault();
        navigate("/chat");
      } else if (command && event.key.toLowerCase() === "k") {
        event.preventDefault();
        document
          .querySelector("textarea[aria-label='Question'], textarea[aria-label='Error log']")
          ?.focus();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate]);

  function removeChat(id) {
    store.remove(id);
    if (String(id) === openId) navigate("/chat");
  }

  function removeAllChats() {
    store.clear();
    if (openId) navigate("/chat");
  }

  const onChat = location.pathname.startsWith("/chat");
  const sidebar = (
    <Sidebar store={store} openId={openId} onDelete={removeChat} onClear={removeAllChats} />
  );
  return (
    <div className="min-h-dvh bg-canvas">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-surface focus:px-3 focus:py-2 focus:shadow-float"
      >
        Skip to content
      </a>
      <SiteHeader wide={onChat} />
      {onChat && (
        <>
          <aside className="fixed top-16 bottom-0 left-0 z-20 hidden w-72 bg-subtle lg:block">
            {sidebar}
          </aside>
          <Dialog
            open={menuOpen}
            onClose={() => setMenuOpen(false)}
            label="Chats"
            className="m-0 h-dvh max-h-dvh w-[min(18rem,85vw)] rounded-none rounded-r-2xl bg-subtle"
          >
            {sidebar}
          </Dialog>
          <div className="flex items-center gap-2 border-b border-line px-3 py-1.5 lg:hidden">
            <Button variant="ghost" size="sm" onClick={() => setMenuOpen(true)}>
              <Menu aria-hidden="true" /> Chats
            </Button>
            <span className="flex-1" />
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => navigate("/chat")}
              aria-label="New chat"
            >
              <Plus aria-hidden="true" />
            </Button>
          </div>
        </>
      )}

      <div className={onChat ? "lg:pl-72" : ""}>
        <main id="main" tabIndex={-1} className="outline-none">
          {access.needCode && <AccessCodeForm onSaved={access.codeSaved} />}
          {statsError && (
            <div className="mx-auto max-w-3xl px-4 pt-6 sm:px-6">
              <Alert tone="danger" role="alert">
                Could not load the index information: {statsError}
              </Alert>
            </div>
          )}
          <Suspense fallback={null}>
            <Outlet key={access.codeNumber} context={{ stats, llmAwake, store }} />
          </Suspense>
        </main>
      </div>
    </div>
  );
}
