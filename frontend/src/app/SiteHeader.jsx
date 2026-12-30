/** The bar at the top: pages, account and the way into the chat. */
import { LogOut, MessageSquare } from "lucide-react";
import { Link, NavLink, useLocation } from "react-router";
import { buttonClass } from "../components/ui/Button.jsx";
import { Logo } from "../components/ui/Logo.jsx";
import { Tooltip } from "../components/ui/Tooltip.jsx";
import { useAuth } from "../hooks/useAuth.jsx";
import { cn } from "../lib/cn.js";

function menu(auth) {
  return [
    ["/results", "Results"],
    ["/sources", "Sources"],
    ["/contact", "Contact"],
    ...(auth.user?.role === "admin" ? [["/admin", "Administration"]] : []),
    ...(auth.accounts ? [] : [["/ops", "Operation"]]),
  ];
}

export default function SiteHeader({ wide = false }) {
  const auth = useAuth();
  const tabs = menu(auth);

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-canvas">
      <div
        className={cn(
          "flex h-16 items-center gap-6 px-4 sm:gap-10 sm:px-8",
          !wide && "mx-auto max-w-6xl",
        )}
      >
        <Link to="/" className="flex rounded-md text-lg">
          <Logo />
        </Link>
        <Tabs tabs={tabs} className="hidden flex-1 md:flex" />
        <div className="ml-auto flex items-center gap-2">
          {auth.user && (
            <>
              <Link
                to="/account"
                aria-label={`Account of ${auth.user.username}`}
                className="rounded-md px-2 py-1 font-medium hover:bg-soft"
              >
                {auth.user.username}
              </Link>
              <Tooltip text="Log out">
                <button
                  type="button"
                  onClick={auth.signOut}
                  aria-label="Log out"
                  className="grid size-8 place-items-center rounded-lg text-muted hover:bg-soft hover:text-ink [&_svg]:size-4"
                >
                  <LogOut aria-hidden="true" />
                </button>
              </Tooltip>
            </>
          )}
          {auth.accounts && !auth.user ? (
            <Link to="/login" className={buttonClass({ variant: "primary" })}>
              Sign in
            </Link>
          ) : (
            <Link
              to="/chat"
              className={buttonClass({
                variant: wide ? "secondary" : "primary",
                className: "ml-2",
              })}
            >
              <MessageSquare aria-hidden="true" /> Chat
            </Link>
          )}
        </div>
      </div>
      <Tabs tabs={tabs} className="flex overflow-x-auto px-4 md:hidden" />
    </header>
  );
}

function Tabs({ tabs, className }) {
  const { pathname } = useLocation();
  return (
    <nav aria-label="Pages" className={cn("h-10 items-stretch gap-6 md:h-16", className)}>
      {tabs.map(([to, label]) => (
        <NavLink
          key={to}
          to={to}
          className={({ isActive }) =>
            cn(
              "flex items-center border-b-4 border-transparent pt-1 whitespace-nowrap text-muted transition-colors hover:text-ink",
              (isActive || (to === "/admin" && pathname === "/ops")) &&
                "border-mark font-semibold text-ink",
            )
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
