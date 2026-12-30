/** The form that asks for an account. */
import { ArrowLeft, MailCheck } from "lucide-react";
import { useState } from "react";
import { signup } from "../../api/index.js";
import { ErrorText } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { Field, inputClass } from "../../components/ui/Input.jsx";
import { cn } from "../../lib/cn.js";

const MIN_PASSWORD = 12;

export default function SignupForm({ onBack }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (password.length < MIN_PASSWORD)
      return setError(`The password needs at least ${MIN_PASSWORD} characters.`);
    if (password !== again) return setError("The two passwords differ.");
    setBusy(true);
    try {
      await signup(username.trim(), password, note.trim());
      setSent(true);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  if (sent)
    return (
      <div className="animate-fade-in rounded-2xl border border-line-strong bg-surface p-6 text-center sm:p-8">
        <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-ok/12 text-ok">
          <MailCheck className="size-6" aria-hidden="true" />
        </span>
        <h1 className="mt-4 text-3xl font-bold tracking-tight">Request sent</h1>
        <p className="mt-2 text-sm text-muted">
          An admin will look at it. Once it is approved, sign in as{" "}
          <span className="font-medium text-ink">{username.trim().toLowerCase()}</span> with the
          password you chose.
        </p>
        <Button variant="primary" size="lg" onClick={onBack} className="mt-6 w-full">
          Back to sign in
        </Button>
      </div>
    );

  return (
    <form
      onSubmit={submit}
      className="animate-fade-in rounded-2xl border border-line-strong bg-surface p-6 sm:p-8"
    >
      <h1 className="text-3xl font-bold tracking-tight">Request an account</h1>
      <p className="mt-1 text-sm text-muted">An admin approves every new account.</p>
      <div className="mt-6 space-y-4">
        <Field
          label="User name"
          id="signup-user"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="username"
          pattern="[A-Za-z0-9_.\-]{3,64}"
          title="3 to 64 letters, digits, dots, dashes or underscores"
          hint="Letters, digits, dots, dashes and underscores."
          autoFocus
          required
        />
        <Field
          label="Password"
          id="signup-password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="new-password"
          hint={`At least ${MIN_PASSWORD} characters.`}
          required
        />
        <Field
          label="Password again"
          id="signup-again"
          type="password"
          value={again}
          onChange={(e) => setAgain(e.target.value)}
          autoComplete="new-password"
          required
        />
        <div className="space-y-1.5">
          <label htmlFor="signup-note" className="block text-sm font-medium">
            About you <span className="font-normal text-muted">(optional)</span>
          </label>
          <textarea
            id="signup-note"
            rows={2}
            maxLength={300}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Name, lab or course, so the admin knows who you are."
            className={cn(inputClass, "resize-none")}
          />
        </div>
      </div>
      <ErrorText>{error}</ErrorText>
      <Button type="submit" variant="primary" size="lg" disabled={busy} className="mt-6 w-full">
        Send request
      </Button>
      <Button variant="ghost" onClick={onBack} className="mt-2 w-full">
        <ArrowLeft aria-hidden="true" /> Back to sign in
      </Button>
    </form>
  );
}
