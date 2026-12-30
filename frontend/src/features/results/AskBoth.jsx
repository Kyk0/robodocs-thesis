/** Asks one question twice, with and without the documentation. */
import { useState } from "react";
import { askCompare, NeedCode } from "../../api/index.js";
import { Alert } from "../../components/ui/Alert.jsx";
import { Badge } from "../../components/ui/Badge.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { Card } from "../../components/ui/Card.jsx";
import { Input } from "../../components/ui/Input.jsx";
import { Section } from "../../components/ui/PageHeader.jsx";
import { useAccess } from "../../hooks/useAccess.jsx";
import AnswerBody from "../chat/AnswerBody.jsx";

const SIDES = [
  ["rag", "Our system (with documentation)", "accent"],
  ["no_rag", "Plain model (no documentation)", "neutral"],
];

export default function AskBoth() {
  const { unauthorized } = useAccess();
  const [question, setQuestion] = useState("");
  const [answers, setAnswers] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    askCompare({ question })
      .then(setAnswers)
      .catch((err) => (err instanceof NeedCode ? unauthorized() : setError(err.message)))
      .finally(() => setBusy(false));
  }

  return (
    <Section
      title="Try one question in both modes"
      description="The question is answered twice, so it takes about twice as long."
      className="mt-12"
    >
      <form onSubmit={submit} className="mt-4 flex flex-wrap gap-2">
        <Input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about the documented tools"
          aria-label="Question"
          className="min-w-0 flex-1 basis-64"
        />
        <Button type="submit" variant="primary" disabled={busy || !question.trim()}>
          {busy ? "Answering twice…" : "Compare"}
        </Button>
      </form>
      {error && (
        <Alert tone="danger" className="mt-4">
          Could not get the answers: {error}
        </Alert>
      )}
      {answers && (
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {SIDES.map(([mode, title, tone]) => (
            <Card key={mode} as="article" className="min-w-0 p-5">
              <h3 className="mb-3 flex items-center gap-2 text-base font-semibold">
                <Badge tone={tone}>{mode === "rag" ? "RAG" : "no RAG"}</Badge>
                {title}
              </h3>
              <AnswerBody
                html={answers[mode].answer_html}
                text={answers[mode].answer}
                streaming={false}
                onCite={() => {}}
              />
            </Card>
          ))}
        </div>
      )}
    </Section>
  );
}
