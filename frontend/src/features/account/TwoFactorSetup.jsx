/** Turns on the second factor: QR code, first code and recovery codes. */
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { confirmTwoFactor, enrollTwoFactor } from "../../api/index.js";
import { ErrorText } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { Card, CardBody, CardHeader } from "../../components/ui/Card.jsx";
import { Field } from "../../components/ui/Input.jsx";
import { useAuth } from "../../hooks/useAuth.jsx";
import RecoveryCodes from "./RecoveryCodes.jsx";

export default function TwoFactorSetup() {
  const { user, refresh } = useAuth();
  const [enrolment, setEnrolment] = useState(null);
  const [code, setCode] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState(null);
  const [error, setError] = useState("");

  async function run(step) {
    setError("");
    try {
      await step();
    } catch (failure) {
      setError(failure.message);
    }
  }

  const start = () => run(async () => setEnrolment(await enrollTwoFactor()));

  function confirm(event) {
    event.preventDefault();
    run(async () => {
      setRecoveryCodes((await confirmTwoFactor(code.trim())).recovery_codes);
      setEnrolment(null);
      await refresh();
    });
  }

  return (
    <Card className="mt-6">
      <CardHeader
        title="Two-factor authentication"
        description={
          user.totp_enabled
            ? "On: signing in asks for a code."
            : "Off. Turn it on to ask for a code from your phone at every sign-in."
        }
        action={
          !user.totp_enabled &&
          !enrolment && (
            <Button variant="primary" onClick={start}>
              Set up
            </Button>
          )
        }
      />
      <CardBody className="pt-0">
        {enrolment && (
          <form onSubmit={confirm} className="mt-4 grid gap-6 sm:grid-cols-[auto_minmax(0,1fr)]">
            <figure className="justify-self-start rounded-xl border border-line bg-white p-3">
              <QRCodeSVG
                value={enrolment.otpauth_uri}
                size={168}
                marginSize={0}
                title="Scan with your authenticator app"
              />
            </figure>
            <div className="min-w-0 space-y-4 text-sm">
              <ol className="list-decimal space-y-1 pl-5 text-muted">
                <li>
                  Scan the picture with an authenticator app (Aegis, Google Authenticator, 1Password
                  …).
                </li>
                <li>Enter the 6-digit number it shows.</li>
              </ol>
              <div>
                <p className="text-sm font-medium text-muted">
                  Cannot scan? Type this key in the app:
                </p>
                <p
                  data-testid="totp-secret"
                  className="mt-1 rounded-lg bg-soft px-3 py-2 font-mono text-sm break-all"
                >
                  {enrolment.secret}
                </p>
                <details className="mt-2">
                  <summary className="text-sm text-muted hover:text-ink">
                    Show the full otpauth link
                  </summary>
                  <p data-testid="totp-uri" className="mt-1 font-mono text-sm break-all text-muted">
                    {enrolment.otpauth_uri}
                  </p>
                </details>
              </div>
              <Field
                label="Code"
                id="totp-code"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                inputMode="numeric"
                autoComplete="one-time-code"
                required
                className="max-w-48"
              />
              <Button type="submit" variant="primary">
                Turn on
              </Button>
            </div>
          </form>
        )}
        <ErrorText>{error}</ErrorText>
        {recoveryCodes && <RecoveryCodes codes={recoveryCodes} username={user.username} />}
      </CardBody>
    </Card>
  );
}
