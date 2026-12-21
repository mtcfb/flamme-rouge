import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { apiGet } from "../api/client";
import type { EditionPage, Who } from "../api/types";
import { ErrorBox, Loading } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { formatDate } from "../lib/time";

const JERSEYS: [string, string][] = [
  ["GC", "Leader"],
  ["POINTS", "Points"],
  ["MOUNTAINS", "Mountains"],
  ["YOUTH", "Best young rider"],
];

function Jersey({ kind, label, who }: { kind: string; label: string; who?: Who }) {
  if (!who?.name) return null;
  return (
    <li className="jersey">
      <span className={`swatch swatch-${kind.toLowerCase()}`} aria-hidden="true" />
      <span className="muted">{label}</span>
      <strong>{who.name}</strong>
      <span className="team">{who.team}</span>
    </li>
  );
}

export function Edition() {
  const { id } = useParams();
  const { data, error, isLoading } = useQuery({
    queryKey: ["edition", id],
    queryFn: () => apiGet<EditionPage>(`/editions/${id}`),
  });
  if (isLoading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const teams = new Map<string, EditionPage["start_list"]>();
  for (const rider of data.start_list) {
    teams.set(rider.team, [...(teams.get(rider.team) ?? []), rider]);
  }
  return (
    <section>
      <p className="crumbs">
        <Link to="/">Races</Link>
      </p>
      <div className="title-row">
        <h1>
          {data.race.name} {data.year}
        </h1>
        <StatusBadge status={data.status} />
      </div>

      {Object.keys(data.jerseys).length > 0 && (
        <>
          <h2 className="section">Jerseys after the last published stage</h2>
          <ul className="jerseys">
            {JERSEYS.map(([kind, label]) => (
              <Jersey key={kind} kind={kind} label={label} who={data.jerseys[kind]} />
            ))}
          </ul>
        </>
      )}

      <h2 className="section">{data.race.kind === "ONE_DAY" ? "The race" : "Stages"}</h2>
      <ol className="stage-list">
        {data.stages.map((s) => (
          <li key={s.stage_id}>
            <Link to={`/stages/${s.stage_id}`} className="stage-row">
              <span className="stage-no">{data.race.kind === "ONE_DAY" ? "" : s.number}</span>
              <span className="stage-main">
                <strong>
                  {s.start_place} – {s.finish_place}
                </strong>
                <span className="muted">
                  {formatDate(s.date)} · {s.distance_km} km · {s.stage_type.toLowerCase()}
                </span>
              </span>
              <span className="stage-side">
                <StatusBadge status={s.status} />
                {s.winner?.name && <span className="muted winner">{s.winner.name}</span>}
              </span>
            </Link>
          </li>
        ))}
      </ol>

      <h2 className="section">Start list</h2>
      {data.start_list.length === 0 ? (
        <p className="muted">No riders yet.</p>
      ) : (
        <div className="teams">
          {[...teams.entries()].map(([team, riders]) => (
            <div key={team} className="team-box">
              <h3>{team}</h3>
              <ul>
                {riders.map((r) => (
                  <li key={r.bib}>
                    <span className="bib">{r.bib}</span> {r.name}{" "}
                    <span className="muted">
                      {r.nationality} · {r.birth_year}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
