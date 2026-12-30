/** The sources page: search in the passages and the list of all tools. */
import { useOutletContext, useSearchParams } from "react-router";
import { Page, PageHeader } from "../../components/ui/PageHeader.jsx";
import { Loading } from "../../components/ui/Skeleton.jsx";
import ChunkSearch from "./ChunkSearch.jsx";
import Library from "./Library.jsx";

export default function SourcesPage() {
  const { stats } = useOutletContext();
  const [params] = useSearchParams();
  const sources = Object.entries(stats?.sources ?? {});

  return (
    <Page>
      <PageHeader
        title="Look it up in the documentation"
        description="Search the same passages that the assistant reads, in the same versions."
      />
      {!stats ? (
        <Loading label="Loading index information…" />
      ) : (
        <>
          <ChunkSearch stats={stats} />
          <section className="mt-24">
            <h2 className="text-3xl leading-tight font-bold tracking-tight sm:text-[2.6rem]">
              What RoboDocs has read
            </h2>
            <p className="mt-3 max-w-2xl text-lg leading-relaxed text-muted">
              {stats.chunks.toLocaleString("en")} passages from {sources.length} sources, all public
              documentation. Pick a tool to see the exact state that was read.
            </p>
            <Library
              key={params.get("tool") ?? ""}
              sources={sources}
              wanted={params.get("tool") ?? ""}
            />
          </section>
          <p className="mt-16 max-w-3xl border-t border-line pt-5 text-sm leading-relaxed text-muted">
            Index {stats.content_id}, built {String(stats.built ?? "").slice(0, 10)}. Language model{" "}
            {stats.llm}, embedding model {stats.embed_model}, reranker {stats.rerank_model}.
          </p>
        </>
      )}
    </Page>
  );
}
