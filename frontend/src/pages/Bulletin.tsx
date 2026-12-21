import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { apiGet } from "../api/client";
import type { BulletinPage, Decision } from "../api/types";
import { ErrorBox, Loading } from "../components/Layout";
import { ResultTable, StandingsTable } from "../components/StandingsTable";

function decisionText(d: Decision): string {
  const bibs = d.bibs.map((b) => `#${b}`).join(", ");
  const p = d.payload;
  switch (d.kind) {
    case "TIME_LIMIT_DECISION":
      return `Time limit, ${bibs}: ${p.answer === "CONFIRM" ? "outside the limit, out of the race" : "reinstated"}`;
    case "FINAL_KM_DECISION":
      return `Final kilometres, ${bibs}: ${p.answer === "GROUP_TIME" ? "given their group's time" : "no protection"}`;
    case "PENALTY":
      return `Penalty, ${bibs}: ${p.amount} ${p.penalty === "TIME" ? "seconds" : `${String(p.penalty).toLowerCase()} points`}`;
    case "RELEGATION":
      return `Relegated, ${bibs}`;
    case "FINE":
      return `Fine, ${bibs}: ${p.amount}`;
    case "DISQUALIFICATION":
      return `Disqualified, ${bibs}`;
    default:
      return `${d.kind}, ${bibs}`;
  }
}

/** A numbered, frozen bulletin. Bulletin 2 and later start with what changed and why. */
export function Bulletin() {
  const { id, number } = useParams();
  const { data, error, isLoading } = useQuery({
    queryKey: ["bulletin", id, number],
    queryFn: () => apiGet<BulletinPage>(`/stages/${id}/bulletins/${number}`),
    staleTime: Infinity,
  });
  if (isLoading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  return (
    <article className="bulletin">
      <p className="crumbs no-print">
        <Link to={`/stages/${id}`}>Back to the stage</Link> ·{" "}
        <button type="button" className="linklike" onClick={() => window.print()}>
          Print
        </button>
      </p>
      <header>
        <p className="muted">Official communiqué of the jury</p>
        <h1>
          Stage {data.stage_number}: {data.start_place} – {data.finish_place} · Bulletin No. {data.number}
        </h1>
      </header>
      {data.changes.length > 0 && (
        <section>
          <h2>What changed since bulletin {data.number - 1}</h2>
          <ul>
            {data.changes.map((c) => (
              <li key={c.correction_id}>
                {c.reason} <span className="muted">({c.role?.toLowerCase()})</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {data.decisions.length > 0 && (
        <section>
          <h2>Decisions of the jury</h2>
          <ul>
            {data.decisions.map((d) => (
              <li key={d.seq}>
                {decisionText(d)}. <span className="muted">Reason: {d.reason}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section>
        <h2>Stage result</h2>
        <ResultTable rows={data.result} official />
      </section>
      {data.gc.length > 0 && (
        <section>
          <h2>General classification</h2>
          <StandingsTable rows={data.gc.slice(0, 20)} timed official />
        </section>
      )}
      <footer className="muted small">
        Published by {data.published_by} on {new Date(data.published_at).toLocaleString("en-GB")} ·
        version {data.version}
      </footer>
    </article>
  );
}
