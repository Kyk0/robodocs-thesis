/** The stored runs of the server: the final runs and those made while the settings were chosen. */
import { useState } from "react";
import { Segmented } from "../../components/ui/Segmented.jsx";
import AskBoth from "./AskBoth.jsx";
import Explore from "./Explore.jsx";
import RetrievalSteps from "./RetrievalSteps.jsx";
import SummaryTables from "./SummaryTables.jsx";
import TestRuns from "./TestRuns.jsx";

const VIEWS = {
  explore: ["Explore", Explore],
  summary: ["Summary", SummaryTables],
  runs: ["Test runs", TestRuns],
  steps: ["Retrieval steps", RetrievalSteps],
  both: ["Ask with and without", AskBoth],
};

export default function Runs() {
  const [view, setView] = useState("runs");
  const Content = VIEWS[view][1];
  return (
    <section>
      <h2 className="max-w-3xl text-3xl leading-tight font-bold tracking-tight">
        The runs behind the settings
      </h2>
      <p className="mt-3 mb-6 max-w-2xl leading-relaxed text-muted">
        These runs are stored on the server. The four final runs use the held-out questions. The
        others use the development questions. They were made while the settings were chosen, so
        their numbers differ from the final ones.
      </p>
      <Segmented
        label="View"
        options={Object.entries(VIEWS).map(([key, [label]]) => [key, label])}
        value={view}
        onChange={setView}
      />
      <Content />
    </section>
  );
}
