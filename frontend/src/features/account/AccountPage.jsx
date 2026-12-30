/** The account page: second factor, password and answer settings. */
import { ChevronDown } from "lucide-react";
import { Badge } from "../../components/ui/Badge.jsx";
import { Card } from "../../components/ui/Card.jsx";
import { Page, PageHeader } from "../../components/ui/PageHeader.jsx";
import { useAuth } from "../../hooks/useAuth.jsx";
import AnswerSettings from "./AnswerSettings.jsx";
import PasswordForm from "./PasswordForm.jsx";
import TwoFactorSetup from "./TwoFactorSetup.jsx";

export default function AccountPage() {
  const { user } = useAuth();
  return (
    <Page className="max-w-3xl">
      <PageHeader
        title="Account"
        description="Your sign-in details. Chats you start are kept with this account on the server."
      />
      <Card className="mt-8 flex items-center gap-4 p-5">
        <span
          aria-hidden="true"
          className="grid size-12 place-items-center rounded-full bg-accent/15 text-lg font-semibold text-accent-strong uppercase"
        >
          {user.username.slice(0, 1)}
        </span>
        <div className="min-w-0">
          <p className="truncate font-semibold">{user.username}</p>
          <p className="text-sm text-muted">
            Signed in as {user.username} ({user.role}).
          </p>
        </div>
        <Badge tone={user.totp_enabled ? "ok" : "neutral"} className="ml-auto">
          {user.totp_enabled ? "2FA on" : "2FA off"}
        </Badge>
      </Card>
      <TwoFactorSetup />
      <PasswordForm />
      <Card className="mt-6 p-5">
        <details className="group">
          <summary className="flex items-center justify-between gap-4">
            <span>
              <span className="block font-semibold">Answer settings</span>
              <span className="text-sm text-muted">
                Model, passages and length. The defaults are the tested ones.
              </span>
            </span>
            <ChevronDown
              className="size-5 shrink-0 text-muted transition-transform group-open:rotate-180"
              aria-hidden="true"
            />
          </summary>
          <AnswerSettings />
        </details>
      </Card>
    </Page>
  );
}
