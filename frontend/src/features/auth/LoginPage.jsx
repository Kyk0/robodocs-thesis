/** The sign-in page: name and password, then the second factor if it is on. */
import { ArrowLeft, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { fetchHealth, login, NeedCode, sendLoginCode } from "../../api/index.js";
import { ErrorText } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { Field } from "../../components/ui/Input.jsx";
import { Logo } from "../../components/ui/Logo.jsx";
import { useAuth } from "../../hooks/useAuth.jsx";
import SignupForm from "./SignupForm.jsx";

const CODE_REFUSED =
  "That code was not accepted. A login waits 5 minutes for its code: after that, start again.";

const COOKIE_NOT_KEPT =
  "Signed in, but this browser did not keep the session cookie. Over plain HTTP the server needs RAG_COOKIE_SECURE=0.";

export default function LoginPage() {
  const { refresh } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [pendingToken, setPendingToken] = useState(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [signupOpen, setSignupOpen] = useState(false);
  const [demo, setDemo] = useState(false);
  const [mode, setMode] = useState("signin");

  useEffect(() => {
    fetchHealth()
      .then((health) => {
        setSignupOpen(Boolean(health.signup));
        setDemo(Boolean(health.demo));
      })
      .catch(() => {});
  }, []);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const reply = pendingToken
        ? await sendLoginCode(pendingToken, code.trim())
        : await login(username.trim(), password);
      if (reply.two_factor_required) setPendingToken(reply.pending_token);
      else await refresh().catch(() => setError(COOKIE_NOT_KEPT));
    } catch (failure) {
      setError(failureText(failure, Boolean(pendingToken)));
    } finally {
      setBusy(false);
    }
  }

  function startAgain() {
    setPendingToken(null);
    setCode("");
    setError("");
  }

  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <header className="flex h-16 items-center justify-between px-4 sm:px-8">
        <Link to="/" className="rounded-md">
          <Logo />
        </Link>
      </header>
      <main className="flex flex-1 items-start justify-center px-4 pt-[8vh] pb-16">
        <div className="w-full max-w-sm">
          {mode === "signup" ? (
            <SignupForm onBack={() => setMode("signin")} />
          ) : (
            <form
              onSubmit={submit}
              className="animate-fade-in rounded-2xl border border-line-strong bg-surface p-6 sm:p-8"
            >
              {pendingToken && (
                <span className="mb-4 grid size-10 place-items-center rounded-xl bg-accent/10 text-accent">
                  <ShieldCheck className="size-5" aria-hidden="true" />
                </span>
              )}
              <h1 className="text-3xl font-bold tracking-tight">
                {pendingToken ? "Two-factor code" : "Sign in"}
              </h1>
              <p className="mt-1 text-sm text-muted">
                {pendingToken
                  ? "Enter the 6-digit code from your authenticator app, or one of your recovery codes."
                  : "The chat needs an account. Sources and results are open to everyone."}
              </p>
              <div className="mt-6 space-y-4">
                {pendingToken ? (
                  <Field
                    label="Code"
                    id="login-code"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    autoComplete="one-time-code"
                    autoFocus
                    required
                    className="font-mono"
                    hint="A recovery code works once; it replaces the app if you lost your phone."
                  />
                ) : (
                  <>
                    <Field
                      label="User name"
                      id="login-user"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      autoComplete="username"
                      autoFocus
                      required
                    />
                    <Field
                      label="Password"
                      id="login-password"
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      autoComplete="current-password"
                      required
                    />
                  </>
                )}
              </div>
              {demo && !pendingToken && (
                <TestAccounts
                  onPick={(name) => {
                    setUsername(name);
                    setPassword(name);
                  }}
                />
              )}
              <ErrorText>{error}</ErrorText>
              <Button
                type="submit"
                variant="primary"
                size="lg"
                disabled={busy}
                className="mt-6 w-full"
              >
                {pendingToken ? "Verify" : "Sign in"}
              </Button>
              {pendingToken && (
                <Button variant="ghost" onClick={startAgain} className="mt-2 w-full">
                  <ArrowLeft aria-hidden="true" /> Start again
                </Button>
              )}
            </form>
          )}
          {mode === "signin" && !pendingToken && signupOpen && (
            <p className="mt-5 text-center text-sm text-muted">
              No account yet?{" "}
              <button
                type="button"
                onClick={() => {
                  setError("");
                  setMode("signup");
                }}
                className="font-medium text-accent hover:text-accent-strong hover:underline"
              >
                Request one
              </button>
            </p>
          )}
          <p className="mt-4 text-center text-sm text-muted">
            You can turn on a second factor under Account.
          </p>
        </div>
      </main>
    </div>
  );
}

function TestAccounts({ onPick }) {
  return (
    <div className="mt-5 rounded-lg bg-mark-soft p-3 text-sm">
      <p>This is the local copy with test accounts. Fill in:</p>
      <div className="mt-2 flex gap-2">
        {["demo", "admin"].map((name) => (
          <Button key={name} size="sm" onClick={() => onPick(name)}>
            {name} / {name}
          </Button>
        ))}
      </div>
    </div>
  );
}

function failureText(failure, waitsForCode) {
  if (!(failure instanceof NeedCode)) return failure.message;
  if (waitsForCode) return CODE_REFUSED;
  if (failure.message.includes("approval"))
    return "Your account request is still waiting for an admin's approval.";
  return "Wrong user name or password.";
}
