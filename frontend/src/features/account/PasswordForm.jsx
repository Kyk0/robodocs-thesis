/** The form that changes the password. */
import { useState } from "react";
import { changePassword } from "../../api/index.js";
import { ErrorText } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { Card, CardBody, CardHeader } from "../../components/ui/Card.jsx";
import { Field } from "../../components/ui/Input.jsx";

export default function PasswordForm() {
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setDone(false);
    try {
      await changePassword(oldPassword, newPassword);
      setOldPassword("");
      setNewPassword("");
      setDone(true);
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <Card as="form" onSubmit={submit} className="mt-6">
      <CardHeader
        title="Change password"
        description="The server checks the current password and the rules for a new one."
      />
      <CardBody className="grid gap-4 sm:grid-cols-2">
        <Field
          label="Current password"
          id="old-password"
          type="password"
          value={oldPassword}
          onChange={(e) => setOldPassword(e.target.value)}
          autoComplete="current-password"
          required
        />
        <Field
          label="New password"
          id="new-password"
          type="password"
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          autoComplete="new-password"
          required
        />
        <div className="sm:col-span-2">
          <ErrorText>{error}</ErrorText>
          {done && (
            <p aria-live="polite" className="mb-3 text-sm text-ok">
              Password changed.
            </p>
          )}
          <Button type="submit" variant="primary">
            Change password
          </Button>
        </div>
      </CardBody>
    </Card>
  );
}
