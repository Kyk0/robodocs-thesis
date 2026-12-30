/** The page for an unknown address. */
import { Link } from "react-router";
import { buttonClass } from "../components/ui/Button.jsx";
import { LogoMark } from "../components/ui/Logo.jsx";

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-items-center px-4 text-center">
      <div>
        <LogoMark className="mx-auto size-10" />
        <p className="mt-6 font-mono text-sm text-muted">404</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">This page does not exist</h1>
        <p className="mt-2 text-muted">The address may be mistyped, or the page has moved.</p>
        <div className="mt-6 flex justify-center gap-2">
          <Link to="/" className={buttonClass()}>
            Home
          </Link>
          <Link to="/chat" className={buttonClass({ variant: "primary" })}>
            Open the assistant
          </Link>
        </div>
      </div>
    </main>
  );
}
