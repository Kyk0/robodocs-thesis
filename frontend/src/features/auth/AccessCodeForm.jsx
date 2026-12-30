/** Asks for the shared code of a server without accounts. */
import { KeyRound } from "lucide-react";
import { useState } from "react";
import { hasSavedCode, saveCode } from "../../api/index.js";
import { Button } from "../../components/ui/Button.jsx";
import { ErrorText } from "../../components/ui/Alert.jsx";
import { Card } from "../../components/ui/Card.jsx";
import { Input } from "../../components/ui/Input.jsx";

export default function AccessCodeForm({ onSaved }) {
  const [code, setCode] = useState("");
  const [rejected] = useState(hasSavedCode);

  function submit(event) {
    event.preventDefault();
    saveCode(code.trim());
    onSaved();
  }

  return (
    <div className="mx-auto max-w-3xl px-4 pt-6 sm:px-6">
      <Card as="form" onSubmit={submit} className="p-5">
        <div className="flex items-start gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-accent/10 text-accent">
            <KeyRound className="size-4" aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <label htmlFor="access-code" className="block text-base font-semibold">
              Access code
            </label>
            <p className="mt-0.5 text-sm text-muted">
              This server needs a code. Ask the administrator for it. It is kept in this browser tab
              only.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Input
                id="access-code"
                type="password"
                autoComplete="off"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                className="w-64 max-w-full font-mono"
              />
              <Button type="submit" variant="primary">
                Use code
              </Button>
            </div>
            <ErrorText>{rejected && "That code was not accepted."}</ErrorText>
          </div>
        </div>
      </Card>
    </div>
  );
}
