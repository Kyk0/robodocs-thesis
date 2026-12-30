/** Asks administrators for their own password, which is sent with every change. */
import { KeyRound } from "lucide-react";
import { useState } from "react";
import { Button } from "../../components/ui/Button.jsx";
import { Dialog } from "../../components/ui/Dialog.jsx";
import { Field } from "../../components/ui/Input.jsx";

export default function PasswordDialog({ request, onSubmit, onClose }) {
  const [password, setPassword] = useState("");

  function submit(event) {
    event.preventDefault();
    onSubmit(password);
    setPassword("");
  }

  return (
    <Dialog open={Boolean(request)} onClose={onClose} label="Confirm with your password">
      <form onSubmit={submit} className="p-5">
        <span className="grid size-10 place-items-center rounded-xl bg-accent/10 text-accent">
          <KeyRound className="size-5" aria-hidden="true" />
        </span>
        <h2 className="mt-3 text-base font-semibold">Confirm with your password</h2>
        <p className="mt-1 text-sm text-muted">
          {request?.title}. Your password is kept for this visit only, so you are asked once.
        </p>
        <Field
          label="Your password"
          id="admin-password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="mt-4"
          autoFocus
          required
        />
        <div className="mt-5 flex justify-end gap-2">
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="primary">
            Confirm
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
