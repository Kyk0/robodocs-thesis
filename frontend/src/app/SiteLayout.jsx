/** The frame of the public pages: header, index information and footer. */
import { Suspense, useEffect, useState } from "react";
import { Outlet } from "react-router";
import { fetchStats } from "../api/index.js";
import { Alert } from "../components/ui/Alert.jsx";
import Footer from "../features/landing/Footer.jsx";
import { AccessProvider } from "../hooks/useAccess.jsx";
import SiteHeader from "./SiteHeader.jsx";

export default function SiteLayout() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchStats()
      .then(setStats)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <AccessProvider>
      <div className="flex min-h-dvh flex-col bg-canvas">
        <SiteHeader />
        <main id="main" tabIndex={-1} className="flex-1 outline-none">
          {error && (
            <div className="mx-auto max-w-3xl px-4 pt-6 sm:px-6">
              <Alert tone="danger" role="alert">
                Could not load the index information: {error}
              </Alert>
            </div>
          )}
          <Suspense fallback={null}>
            <Outlet context={{ stats }} />
          </Suspense>
        </main>
        <Footer />
      </div>
    </AccessProvider>
  );
}
