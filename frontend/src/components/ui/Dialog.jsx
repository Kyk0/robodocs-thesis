/** A modal window, and the question before something is deleted. */
import { useEffect, useRef } from "react";
import { cn } from "../../lib/cn.js";
import { Button } from "./Button.jsx";

export function Dialog({ open, onClose, className, children, label }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions -- the browser closes it with Escape
    <dialog
      ref={ref}
      aria-label={label}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      className={cn(
        "m-auto max-h-[85dvh] w-[min(28rem,calc(100vw-2rem))] rounded-2xl border border-line bg-surface p-0 text-ink shadow-float",
        className,
      )}
    >
      {open && children}
    </dialog>
  );
}

export function ConfirmDialog({ open, title, text, confirm, onConfirm, onClose }) {
  return (
    <Dialog open={open} onClose={onClose} label={title}>
      <div className="p-5">
        <h2 className="text-base font-semibold">{title}</h2>
        <p className="mt-1.5 text-sm text-muted">{text}</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="danger"
            onClick={() => {
              onConfirm();
              onClose();
            }}
          >
            {confirm}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
