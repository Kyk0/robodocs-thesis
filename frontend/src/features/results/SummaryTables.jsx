/** The summary of the development run, each table with a chart if it holds shares. */
import { fetchSummary } from "../../api/index.js";
import { Alert } from "../../components/ui/Alert.jsx";
import { GroupedBars, StackedBars } from "../../components/ui/Bars.jsx";
import { Card } from "../../components/ui/Card.jsx";
import { DataTable } from "../../components/ui/DataTable.jsx";
import { Loading } from "../../components/ui/Skeleton.jsx";
import { useApi } from "../../hooks/useApi.js";
import { summaryChart } from "../../lib/summaryChart.js";

export default function SummaryTables() {
  const { data, error } = useApi(fetchSummary);
  if (error)
    return (
      <Alert tone="danger" className="mt-6">
        Could not load the summary: {error}
      </Alert>
    );
  if (!data) return <Loading label="Loading the summary…" />;

  return (
    <div className="mt-6 space-y-6">
      <p className="text-sm text-muted">
        The live configuration ({data.bundle}), development question sets only.
      </p>
      {data.tables.map((table) => {
        const chart = summaryChart(table);
        return (
          <Card key={table.title} as="section" className="p-5">
            <h3 className="text-base font-semibold">{table.title}</h3>
            <DataTable head={table.head} rows={table.rows} />
            {chart && (
              <div aria-hidden="true" className="mt-3 rounded-xl border border-line bg-subtle p-4">
                {chart.kind === "stacked" ? (
                  <StackedBars rows={chart.rows} series={chart.series} />
                ) : (
                  <GroupedBars rows={chart.rows} series={chart.series} max={100} />
                )}
              </div>
            )}
            <p className="mt-3 text-xs leading-relaxed text-muted">{table.note}</p>
            {table.footnote && (
              <p className="mt-1 text-xs leading-relaxed text-muted">{table.footnote}</p>
            )}
          </Card>
        );
      })}
    </div>
  );
}
