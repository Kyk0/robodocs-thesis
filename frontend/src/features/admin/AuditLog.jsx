/** The activity list: who signed in and what administrators changed. */
import { AUDIT_PAGE as PAGE } from "../../api/index.js";
import { Button } from "../../components/ui/Button.jsx";
import { cn } from "../../lib/cn.js";
import { when } from "./format.js";

const EVENTS = {
  login_ok: ["Signed in", "ok"],
  login_failed: ["Wrong password", "warn"],
  login_refused: ["Sign-in refused", "warn"],
  password_ok_2fa_pending: ["Password ok, waiting for code", "neutral"],
  logout: ["Signed out", "neutral"],
  recovery_code_used: ["Used a recovery code", "warn"],
  "2fa_enabled": ["Turned on 2FA", "ok"],
  "user.signup_requested": ["Requested an account", "accent"],
  "user.approved": ["Approved", "ok"],
  "user.rejected": ["Rejected", "warn"],
  "user.created": ["Created", "ok"],
  "user.deleted": ["Deleted", "danger"],
  "user.role_changed": ["Role changed", "accent"],
  "user.disabled": ["Disabled", "danger"],
  "user.enabled": ["Enabled", "ok"],
  "user.password_reset": ["Password reset", "warn"],
  "user.2fa_reset": ["2FA reset", "warn"],
  "user.sessions_revoked": ["Signed out everywhere", "neutral"],
  "user.password_changed": ["Changed password", "neutral"],
  "user.2fa_disabled": ["Turned off 2FA", "warn"],
  "user.locked": ["Locked after wrong passwords", "danger"],
  "admin.denied": ["Admin action refused", "danger"],
  "admin.reauth_failed": ["Admin password wrong", "danger"],
  "admin.bootstrapped": ["First admin created", "accent"],
};

const DOTS = {
  ok: "bg-ok",
  accent: "bg-accent",
  warn: "bg-warn",
  danger: "bg-danger",
  neutral: "bg-line-strong",
};

const details = (entry) =>
  Object.entries(entry.details ?? {})
    .filter(([, value]) => value != null)
    .map(([key, value]) => `${key}: ${value}`)
    .join(", ");

export default function AuditLog({ audit, offset, onPage }) {
  const last = Math.min(offset + PAGE, audit.total);
  return (
    <>
      <ol className="mt-5 space-y-4 border-l-2 border-line pl-5">
        {audit.entries.map((entry) => {
          const [label, tone] = EVENTS[entry.event] ?? [entry.event, "neutral"];
          const extra = details(entry);
          return (
            <li key={entry.id} className="relative leading-snug" title={entry.event}>
              <span
                aria-hidden="true"
                className={cn(
                  "absolute top-1.5 -left-[1.63rem] size-2.5 rounded-full ring-4 ring-canvas",
                  DOTS[tone],
                )}
              />
              <p>
                <span className="font-semibold">{entry.actor ?? "Somebody"}</span>{" "}
                {label[0].toLowerCase() + label.slice(1)}
                {entry.target && entry.target !== entry.actor && ` (${entry.target})`}
              </p>
              <p className="text-sm text-muted">
                {when(entry.at)}
                {extra && `, ${extra}`}
              </p>
            </li>
          );
        })}
      </ol>
      {audit.total > PAGE && (
        <div className="mt-3 flex items-center justify-end gap-2 text-sm text-muted">
          {offset + 1}–{last} of {audit.total}
          <Button size="sm" disabled={offset === 0} onClick={() => onPage(offset - PAGE)}>
            Newer
          </Button>
          <Button size="sm" disabled={last >= audit.total} onClick={() => onPage(offset + PAGE)}>
            Older
          </Button>
        </div>
      )}
    </>
  );
}
