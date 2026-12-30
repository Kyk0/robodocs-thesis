/** The chat page: start screen, conversation, question box and the source beside it. */
import { useEffect, useState } from "react";
import { useOutletContext } from "react-router";
import { fetchExamples, fetchSettings, NeedCode } from "../../api/index.js";
import { useAccess } from "../../hooks/useAccess.jsx";
import { cn } from "../../lib/cn.js";
import { loadSettings, settingsBody } from "../../lib/settings.js";
import { ALL_DOCS, stackFromText, stackText } from "../../lib/stack.js";
import Composer from "./Composer.jsx";
import LlmAsleepBanner from "./LlmAsleepBanner.jsx";
import SourcePanel from "./SourcePanel.jsx";
import Turn, { citedHits } from "./Turn.jsx";
import { useConversation } from "./useConversation.js";
import { Examples, Welcome } from "./Welcome.jsx";

export default function ChatPage({ chat, onChatSaved }) {
  const { stats, llmAwake } = useOutletContext();
  const { unauthorized } = useAccess();
  const { turns, busy, send, stop } = useConversation(chat, onChatSaved);
  const [stack, setStack] = useState(() => lastStack(chat));
  const [useDocs, setUseDocs] = useState(true);
  const [chosen, setChosen] = useState({ rag: {}, generation: {} });
  const [source, setSource] = useState(null);
  const [examples, setExamples] = useState(null);
  const asleep = llmAwake === false;

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the default is known only after loading
    if (stats && !stack) setStack(ALL_DOCS);
  }, [stats, stack]);

  useEffect(() => {
    fetchSettings()
      .then((info) => setChosen(settingsBody(loadSettings(info), info)))
      .catch((error) => error instanceof NeedCode && unauthorized());
    fetchExamples()
      .then(setExamples)
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps -- read once, when the chat is opened
  }, []);

  useEffect(() => {
    if (turns.length > 0) window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
  }, [turns.length]);

  function ask({ question, debug, stack: askedStack = stack }) {
    setSource(null);
    send({
      question,
      debug,
      asked: {
        stack: stackText(askedStack),
        rag: { ...chosen.rag, rag: useDocs },
        generation: chosen.generation,
      },
    });
  }

  function askExample(example) {
    if (asleep) return;
    const exampleStack = stackFromText(example.stack);
    setStack(exampleStack);
    ask({ question: example.question, debug: false, stack: exampleStack });
  }

  const composer = (
    <Composer
      stats={stats}
      stack={stack}
      onStackChange={setStack}
      useDocs={useDocs}
      onUseDocsChange={setUseDocs}
      busy={busy}
      blocked={asleep}
      onAsk={ask}
      onStop={stop}
    />
  );

  if (turns.length === 0) {
    return (
      <div className="mx-auto w-full max-w-[46rem] px-4 pt-14 pb-16 sm:px-8 lg:pt-28">
        {asleep && <LlmAsleepBanner />}
        <Welcome stats={stats} />
        {composer}
        <Examples examples={examples} onPick={askExample} disabled={asleep} />
      </div>
    );
  }
  const hits = citedHits(turns.find((turn) => turn.id === source?.turn)?.result);
  return (
    <div className={cn(hits.length > 0 && "xl:pr-[42vw]")}>
      <div className="mx-auto flex min-h-[calc(100dvh-4rem)] w-full max-w-[46rem] flex-col px-4 sm:px-8">
        <div className="flex-1 space-y-16 pt-10 pb-12">
          {turns.map((turn) => (
            <Turn
              key={turn.id}
              turn={turn}
              openSource={source?.turn === turn.id ? source.n : null}
              onOpenSource={(n) => setSource({ turn: turn.id, n })}
            />
          ))}
        </div>
        <div className="sticky bottom-0 bg-canvas pt-2 pb-4">
          {asleep && <LlmAsleepBanner />}
          {composer}
          <p className="mt-2 text-sm text-muted">Answers can be wrong. Check the cited pages.</p>
        </div>
      </div>
      {hits.length > 0 && (
        <SourcePanel
          hits={hits}
          active={source.n}
          onSelect={(n) => setSource({ ...source, n })}
          onClose={() => setSource(null)}
        />
      )}
    </div>
  );
}

function lastStack(chat) {
  const text = chat?.turns.at(-1)?.asked?.stack;
  return text == null ? null : stackFromText(text);
}
