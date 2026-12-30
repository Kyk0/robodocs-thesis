/** A framed message in the page: information, warning or error. */
import { AlertTriangle, CircleAlert, Info } from "lucide-react";
import { cn } from "../../lib/cn.js";

const TONES = {
  info: ["border-line bg-subtle text-ink", Info],
  warn: ["border-warn/30 bg-warn/8 text-warn", AlertTriangle],
  danger: ["border-danger/30 bg-danger/8 text-danger", CircleAlert],
};

export function Alert({ tone = "info", title, children, className, ...props }) {
  const [look, Icon] = TONES[tone];
  return (
    <div
      className={cn("flex gap-3 rounded-xl border px-4 py-3 text-sm", look, className)}
      {...props}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div className="min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        <div className={title ? "mt-0.5" : ""}>{children}</div>
      </div>
    </div>
  );
}

export const ErrorText = ({ children }) =>
  children ? (
    <Alert tone="danger" role="alert" className="mt-4">
      {children}
    </Alert>
  ) : null;
