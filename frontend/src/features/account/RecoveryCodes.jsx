/** The recovery codes, shown once to copy or download. */
import { Check, Copy, Download } from "lucide-react";
import { Alert } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { useCopy } from "../../hooks/useCopy.js";

export default function RecoveryCodes({ codes, username }) {
  const { copied, copy } = useCopy();
  const text = `Recovery codes for ${username} (RoboDocs). Each works once.\n\n${codes.join("\n")}\n`;

  function download() {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `recovery-codes-${username}.txt`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <Alert tone="warn" title="Save your recovery codes now" className="mt-5">
      <p>
        They are shown only this once. Each one signs you in a single time if you lose your
        authenticator app.
      </p>
      <ul
        data-testid="recovery-codes"
        className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1 rounded-lg border border-line bg-surface p-3 font-mono text-sm text-ink sm:grid-cols-2"
      >
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button size="sm" onClick={() => copy(text)}>
          {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}{" "}
          {copied ? "Copied" : "Copy all"}
        </Button>
        <Button size="sm" onClick={download}>
          <Download aria-hidden="true" /> Download .txt
        </Button>
      </div>
    </Alert>
  );
}
