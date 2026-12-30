/** The stored runs: one for its tables, two for a comparison. */
import { useEffect, useState } from "react";
import { fetchBundle, fetchBundles, fetchPaired, NeedCode } from "../../api/index.js";
import { Alert } from "../../components/ui/Alert.jsx";
import { Loading } from "../../components/ui/Skeleton.jsx";
import { useAccess } from "../../hooks/useAccess.jsx";
import { useApi } from "../../hooks/useApi.js";
import BundleCompare from "./BundleCompare.jsx";
import BundleDetail from "./BundleDetail.jsx";
import BundleList from "./BundleList.jsx";

export default function TestRuns() {
  const { unauthorized } = useAccess();
  const runs = useApi(fetchBundles);
  const paired = useApi(fetchPaired);
  const [picked, setPicked] = useState([]);
  const [loaded, setLoaded] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the old tables go away at once
    setLoaded([]);
    setError("");
    Promise.all(picked.map((name) => fetchBundle(name)))
      .then((bundles) => current && setLoaded(bundles))
      .catch((e) => current && (e instanceof NeedCode ? unauthorized() : setError(e.message)));
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only another choice needs another request
  }, [picked]);

  function toggle(name) {
    setPicked((now) =>
      now.includes(name) ? now.filter((n) => n !== name) : [...now, name].slice(-2),
    );
  }

  const failed = runs.error || paired.error || error;
  if (failed)
    return (
      <Alert tone="danger" className="mt-6">
        Could not load the test runs: {failed}
      </Alert>
    );
  if (!runs.data) return <Loading label="Loading test runs…" />;

  const rows = runs.data.bundles;
  const pickedRows = picked.map((name) => rows.find((r) => r.bundle === name));
  const ready = loaded.map((b) => b.bundle).join() === picked.join();
  return (
    <div className="mt-6">
      <p className="max-w-3xl text-sm leading-relaxed text-muted">
        One row per run of the evaluation suite: a model with a configuration. Tick one run for its
        tables, two to compare them.
      </p>
      <BundleList rows={rows} picked={picked} onToggle={toggle} />
      {ready && loaded.length === 1 && <BundleDetail bundle={loaded[0]} row={pickedRows[0]} />}
      {ready && loaded.length === 2 && (
        <BundleCompare rows={pickedRows} bundles={loaded} paired={paired.data?.rows ?? []} />
      )}
    </div>
  );
}
