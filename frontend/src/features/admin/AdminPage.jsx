/** The administration page: requests, users and activity. */
import { useCallback, useEffect, useRef, useState } from "react";
import {
  approveUser,
  createUser,
  deleteUser,
  listAudit,
  listUsers,
  rejectUser,
  resetPassword,
  resetTwoFactor,
  revokeSessions,
  updateUser,
} from "../../api/index.js";
import { Alert, ErrorText } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { ConfirmDialog } from "../../components/ui/Dialog.jsx";
import { Input } from "../../components/ui/Input.jsx";
import { Page, PageHeader } from "../../components/ui/PageHeader.jsx";
import { useAuth } from "../../hooks/useAuth.jsx";
import AdminTabs from "./AdminTabs.jsx";
import AuditLog from "./AuditLog.jsx";
import { when } from "./format.js";
import PasswordDialog from "./PasswordDialog.jsx";
import SignupRequests from "./SignupRequests.jsx";
import UserTable from "./UserTable.jsx";

const NEEDS_2FA =
  "Admin pages need two-factor sign-in: turn it on under Account, then open this page again.";

export default function AdminPage() {
  const { user: me } = useAuth();
  const [all, setAll] = useState([]);
  const [shown, setShown] = useState([]);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [audit, setAudit] = useState({ entries: [], total: 0 });
  const [auditOffset, setAuditOffset] = useState(0);
  const [newName, setNewName] = useState("");
  const [error, setError] = useState("");
  const [temporary, setTemporary] = useState(null);
  const [asking, setAsking] = useState(null);
  const [confirming, setConfirming] = useState(null);
  const savedPassword = useRef("");

  const load = useCallback(async () => {
    try {
      const [everyone, filtered, log] = await Promise.all([
        listUsers(),
        listUsers(query, status),
        listAudit(auditOffset),
      ]);
      setAll(everyone.users);
      setShown(filtered.users);
      setAudit(log);
    } catch (failure) {
      setError(
        failure.code === "two_factor_required" || failure.status === 403
          ? NEEDS_2FA
          : failure.message,
      );
    }
  }, [query, status, auditOffset]);

  useEffect(() => {
    const timer = setTimeout(load, 200);
    return () => clearTimeout(timer);
  }, [load]);

  async function perform(action) {
    setError("");
    setTemporary(null);
    try {
      const reply = await action(savedPassword.current);
      if (reply?.temporary_password) setTemporary(reply);
      await load();
    } catch (failure) {
      if (failure.code === "reauth_failed") savedPassword.current = "";
      setError(failure.message);
    }
  }

  function run(title, action) {
    if (savedPassword.current) return perform(action);
    setAsking({ title, action });
  }

  const confirmThen = (title, text, confirm, action) =>
    setConfirming({ title, text, confirm, onConfirm: () => run(title, action) });

  const actions = {
    role: (user, role) =>
      run(`Make ${user.username} ${role}`, (password) => updateUser(user.id, { role }, password)),
    status: (user, status) =>
      run(`${status === "active" ? "Enable" : "Disable"} ${user.username}`, (password) =>
        updateUser(user.id, { status }, password),
      ),
    resetPassword: (user) =>
      run(`New password for ${user.username}`, (password) => resetPassword(user.id, password)),
    resetTwoFactor: (user) =>
      confirmThen(
        `Reset 2FA of ${user.username}?`,
        "They sign in with the password only until they set it up again.",
        "Reset 2FA",
        (password) => resetTwoFactor(user.id, password),
      ),
    signOut: (user) =>
      run(`Sign ${user.username} out`, (password) => revokeSessions(user.id, password)),
    remove: (user) =>
      confirmThen(
        `Delete ${user.username}?`,
        "Their account and chats are deleted for good.",
        "Delete",
        (password) => deleteUser(user.id, password),
      ),
  };

  function create(event) {
    event.preventDefault();
    const name = newName.trim();
    run(`Create ${name}`, async (password) => {
      const reply = await createUser(name, password);
      setNewName("");
      return reply;
    });
  }

  const requests = all.filter((user) => user.status === "pending");
  return (
    <Page>
      <PageHeader title="Administration" />
      <AdminTabs />
      {error && <ErrorText>{error}</ErrorText>}
      {temporary && (
        <Alert
          tone="info"
          title={`One-time password for ${temporary.user.username}`}
          className="mt-4"
        >
          <code data-testid="temporary-password" className="font-mono select-all">
            {temporary.temporary_password}
          </code>{" "}
          Give it to them now: it is shown once and works until {when(temporary.expires)}.
        </Alert>
      )}

      {requests.length > 0 && (
        <SignupRequests
          requests={requests}
          onApprove={(user) =>
            run(`Approve ${user.username}`, (password) => approveUser(user.id, password))
          }
          onReject={(user) =>
            confirmThen(
              `Reject ${user.username}?`,
              "The request is deleted; they can ask again.",
              "Reject",
              (password) => rejectUser(user.id, password),
            )
          }
        />
      )}
      <div className="mt-12 grid gap-x-14 gap-y-14 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <section className="min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-2xl font-bold tracking-tight">
              Users{" "}
              <span className="font-normal text-muted tabular-nums">
                {all.length - requests.length}
              </span>
            </h2>
            <form onSubmit={create} className="flex items-center gap-2">
              <Input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Name of a new user"
                aria-label="New user name"
                className="w-48"
              />
              <Button type="submit" variant="primary" disabled={!newName.trim()}>
                Create
              </Button>
            </form>
          </div>
          <UserTable
            users={shown.filter((user) => user.status !== "pending" || status === "pending")}
            me={me}
            query={query}
            onQuery={setQuery}
            status={status}
            onStatus={setStatus}
            actions={actions}
          />
        </section>
        <section className="min-w-0">
          <h2 className="text-2xl font-bold tracking-tight">Activity</h2>
          <AuditLog audit={audit} offset={auditOffset} onPage={setAuditOffset} />
        </section>
      </div>

      <PasswordDialog
        request={asking}
        onClose={() => setAsking(null)}
        onSubmit={(entered) => {
          savedPassword.current = entered;
          const { action } = asking;
          setAsking(null);
          perform(action);
        }}
      />
      <ConfirmDialog
        open={Boolean(confirming)}
        title={confirming?.title}
        text={confirming?.text}
        confirm={confirming?.confirm}
        onConfirm={() => confirming.onConfirm()}
        onClose={() => setConfirming(null)}
      />
    </Page>
  );
}
