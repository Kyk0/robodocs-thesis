/** The two administrator pages. Without accounts there is only the operation page. */
import { NavLink } from "react-router";
import { useAuth } from "../../hooks/useAuth.jsx";
import { cn } from "../../lib/cn.js";

export default function AdminTabs() {
  const { user } = useAuth();
  if (user?.role !== "admin") return null;
  return (
    <nav aria-label="Administration" className="mt-8 flex gap-6 border-b border-line">
      {[
        ["/admin", "Accounts"],
        ["/ops", "Operation"],
      ].map(([to, label]) => (
        <NavLink
          key={to}
          to={to}
          className={({ isActive }) =>
            cn(
              "-mb-px border-b-4 border-transparent py-2 text-muted hover:text-ink",
              isActive && "border-mark font-semibold text-ink",
            )
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
