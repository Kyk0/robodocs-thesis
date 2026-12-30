/** People who wait for an account, shown first because somebody is waiting. */
import { Button } from "../../components/ui/Button.jsx";
import { when } from "./format.js";

export default function SignupRequests({ requests, onApprove, onReject }) {
  return (
    <section className="mt-10 rounded-2xl bg-mark-soft p-6">
      <h2 className="text-xl font-bold tracking-tight">
        {requests.length === 1 ? "One person is" : `${requests.length} people are`} waiting for an
        account
      </h2>
      <ul className="mt-4 space-y-2">
        {requests.map((user) => (
          <li
            key={user.id}
            className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl bg-canvas px-5 py-4"
          >
            <div className="min-w-0 flex-1 basis-60">
              <p className="text-lg leading-tight font-semibold">{user.username}</p>
              <p className="mt-0.5 text-muted">{user.signup_note || "No note"}</p>
            </div>
            <span className="text-sm text-muted">{when(user.created)}</span>
            <div className="flex gap-2">
              <Button onClick={() => onReject(user)}>Reject</Button>
              <Button variant="primary" onClick={() => onApprove(user)}>
                Approve
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
