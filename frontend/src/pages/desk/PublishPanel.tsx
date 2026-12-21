import { useState } from "react";
import { Link } from "react-router-dom";

import { errorText } from "../../api/client";
import { CHECK_TITLES } from "./describe";
import type { PublishPreview } from "./types";

/** What publishing will put in the bulletin, and what it does to the stages after this one. */
export function PublishPanel({
  preview,
  canPublish,
  onPublish,
}: {
  preview: PublishPreview;
  canPublish: boolean;
  onPublish: () => Promise<void>;
}) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const blocked = preview.open_checks.length > 0;

  async function publish() {
    setBusy(true);
    setError(null);
    try {
      await onPublish();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel" aria-labelledby="publish-title">
      <h2 id="publish-title">Publish version {preview.version}</h2>
      {blocked ? (
        <div className="error" role="status">
          {preview.open_checks.length} open {preview.open_checks.length === 1 ? "check" : "checks"} first:{" "}
          {preview.open_checks.map((c) => `${CHECK_TITLES[c.kind]} ${c.bibs.map((b) => `#${b}`).join(", ")}`).join("; ")}
        </div>
      ) : (
        <p className="muted">Nothing open. Publishing freezes this result as the next numbered bulletin.</p>
      )}
      {preview.changes.length > 0 && (
        <>
          <h3>Corrections in this bulletin</h3>
          <ul>
            {preview.changes.map((c) => (
              <li key={c.correction_id}>{c.reason}</li>
            ))}
          </ul>
        </>
      )}
      {preview.decisions.length > 0 && (
        <>
          <h3>Decisions ({preview.decisions.length})</h3>
          <ul>
            {preview.decisions.map((d) => (
              <li key={d.seq}>
                {d.kind.toLowerCase().replace(/_/g, " ")} {d.bibs.map((b) => `#${b}`).join(", ")}: {d.reason}
              </li>
            ))}
          </ul>
        </>
      )}
      {preview.out.length > 0 && (
        <p className="muted small">Out: {preview.out.map((o) => `#${o.bib} ${o.status}`).join(", ")}</p>
      )}
      {preview.later_stages.length > 0 && (
        <>
          <h3>Later stages</h3>
          <ul>
            {preview.later_stages.map((s) => (
              <li key={s.stage_id}>
                <Link to={`/staff/stages/${s.stage_id}`}>Stage {s.number}</Link>:{" "}
                {s.effect === "REISSUE"
                  ? "standings change; it needs a new bulletin."
                  : "standings are recalculated."}
              </li>
            ))}
          </ul>
        </>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {canPublish && (
        <button type="button" className="primary" disabled={blocked || busy} onClick={publish}>
          Publish bulletin
        </button>
      )}
    </section>
  );
}
