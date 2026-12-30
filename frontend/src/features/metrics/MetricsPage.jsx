/** The operation page: requests, answers, times, refusals and errors. */
import { RefreshCw } from "lucide-react";
import { useState } from "react";
import { fetchMetrics } from "../../api/index.js";
import { StatTiles } from "../../components/StatTiles.jsx";
import { Alert } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { Page, PageHeader } from "../../components/ui/PageHeader.jsx";
import { Segmented } from "../../components/ui/Segmented.jsx";
import { Loading } from "../../components/ui/Skeleton.jsx";
import { useApi } from "../../hooks/useApi.js";
import {
  countRows,
  ERROR_LABELS,
  FINISH_LABELS,
  formatTime,
  GUARD_LABELS,
  RATING_LABELS,
  WINDOWS,
} from "../../lib/metrics.js";
import AdminTabs from "../admin/AdminTabs.jsx";
import CountBars from "./CountBars.jsx";
import LatencyTable from "./LatencyTable.jsx";

export default function MetricsPage() {
  const [range, setRange] = useState("24h");
  const [loadNumber, setLoadNumber] = useState(1);
  const { data, error } = useApi(() => fetchMetrics(range), [range, loadNumber]);

  return (
    <Page>
      <PageHeader
        title="Administration"
        actions={
          <>
            <Segmented label="Time window" options={WINDOWS} value={range} onChange={setRange} />
            <Button size="sm" variant="ghost" onClick={() => setLoadNumber(loadNumber + 1)}>
              <RefreshCw aria-hidden="true" /> Refresh
            </Button>
          </>
        }
      />
      <AdminTabs />
      {error && (
        <Alert tone="danger" className="mt-8">
          Could not load the metrics: {error}
        </Alert>
      )}
      {!error && !data && <Loading label="Loading the metrics…" />}
      {!error && data && <Numbers data={data} />}
    </Page>
  );
}

function Numbers({ data }) {
  const tiles = [
    { label: "Requests", value: data.requests.total },
    { label: "Questions", value: data.requests.questions },
    { label: "Answers", value: data.answers.total },
    { label: "Refusals", value: data.answers.refused },
    { label: "Small-talk replies", value: data.answers.small_talk },
    { label: "Refused by a guard", value: data.guard.total },
    { label: "Model asleep (503)", value: data.llm_asleep, alert: true },
    { label: "Errors", value: data.errors.total, alert: true },
  ];
  return (
    <>
      <p className="mt-6 text-sm text-muted">
        {formatTime(data.from)} to {formatTime(data.to)}, server time.
      </p>
      <StatTiles tiles={tiles} className="mt-3" />
      <LatencyTable latency={data.latency_ms} />
      <div className="mt-14 grid gap-x-14 gap-y-14 lg:grid-cols-2">
        <CountBars
          title="Answers by outcome"
          rows={countRows(data.answers.by_finish_reason, FINISH_LABELS)}
          empty="No answers in this time."
        />
        <CountBars
          title="Most asked tools"
          rows={data.stacks.map((s) => [s.stack, s.answers])}
          empty="No answers in this time."
          note="Answers per selected tool; an answer for several tools counts once for each."
        />
        <CountBars
          title="Requests refused by a guard"
          rows={countRows(data.guard.by_kind, GUARD_LABELS)}
          empty="No refused requests in this time."
          note="Refused before any work was done: bad or too long input, too many questions, no free slot, no access code."
        />
        <CountBars
          title="Errors by type"
          rows={countRows(data.errors.by_kind, ERROR_LABELS)}
          tone="danger"
          empty="No errors in this time."
          note={`Failures while answering. Not counted here: ${data.llm_asleep} questions asked while the model was asleep, ${data.client_gone} pages closed before the answer was finished.`}
        />
        <CountBars
          title="Ratings"
          rows={countRows(data.ratings, RATING_LABELS).filter(([, n]) => n > 0)}
          empty="No ratings in this time."
          note="The last rating of each answer counts."
        />
        <CountBars
          title="Requests by address"
          rows={countRows(data.requests.by_path)}
          tone="muted"
          empty="No requests in this time."
        />
      </div>
      <LogReach from={data.log_from} />
    </>
  );
}

function LogReach({ from }) {
  return (
    <p className="mt-8 max-w-3xl text-sm leading-relaxed text-muted">
      Requests, refused requests and errors come from the request log, which starts again with every
      server start
      {from.requests
        ? ` (it now begins at ${formatTime(from.requests)})`
        : " (it is empty or not found)"}
      . Answers, response times, tools and ratings also come from the query log, which is kept
      across restarts
      {from.answers
        ? ` (it begins at ${formatTime(from.answers)})`
        : " (it is empty or switched off)"}
      .
    </p>
  );
}
