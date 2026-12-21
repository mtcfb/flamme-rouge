import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { apiGet } from "../api/client";
import type { ChangesPage, Standings, StagePage } from "../api/types";
import { ErrorBox, Loading } from "../components/Layout";
import { ResultTable, StandingsTable, TeamTable } from "../components/StandingsTable";
import { StatusBadge } from "../components/StatusBadge";
import { VersionNotice } from "../components/VersionNotice";
import { formatClock, formatDate, formatTime } from "../lib/time";
import { useStageLive } from "../lib/useStageLive";

const TABS = [
  ["result", "Stage"],
  ["gc", "General"],
  ["points", "Points"],
  ["mountains", "Mountains"],
  ["youth", "Youth"],
  ["teams", "Teams"],
] as const;
type Tab = (typeof TABS)[number][0];

function LiveView({ page }: { page: StagePage }) {
  const live = page.live;
  if (!live) return <p className="muted">The race has started; nothing recorded yet.</p>;
  const names = Object.fromEntries(page.checkpoints.map((c) => [String(c.id), c]));
  return (
    <div className="live">
      <p className="muted">
        Live: finishers as the timekeepers record them. Standings appear once the finish is closed.
      </p>
      {Object.entries(live.passages).length > 0 && (
        <>
          <h2 className="section">On the road</h2>
          <ul className="passages">
            {Object.entries(live.passages).map(([id, riders]) => (
              <li key={id}>
                <strong>
                  {names[id]?.kind === "CLIMB" ? "Climb" : "Sprint"} · {names[id]?.name ?? "Checkpoint"}
                  {names[id]?.category ? ` (cat. ${names[id].category})` : ""} · km {names[id]?.km}
                </strong>
                <span className="muted">
                  {riders.slice(0, 5).map((r, i) => `${i + 1}. ${r.name}`).join("  ")}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      {live.out.length > 0 && (
        <p className="muted">
          Out: {live.out.map((r) => `${r.name} (${r.status})`).join(", ")}
        </p>
      )}
      <h2 className="section">Finish</h2>
      {live.finishers.length === 0 ? (
        <p className="muted">No finishers yet.</p>
      ) : (
        <table className="standings">
          <thead>
            <tr>
              <th className="num">#</th>
              <th>Rider</th>
              <th className="num">Time</th>
            </tr>
          </thead>
          <tbody>
            {[...live.finishers]
              .sort((a, b) => (a.raw_place ?? 9999) - (b.raw_place ?? 9999) || (a.time_ms ?? 0) - (b.time_ms ?? 0))
              .map((r) => (
                <tr key={r.bib}>
                  <td className="num">{r.raw_place ?? ""}</td>
                  <td className="rider">
                    <span className="name">{r.name}</span>
                    <span className="team">{r.team}</span>
                  </td>
                  <td className="num">{formatClock(r.time_ms)}</td>
                </tr>
              ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function Results({ page, version }: { page: StagePage; version: number | null }) {
  const [tab, setTab] = useState<Tab>("result");
  const { data, error, isLoading } = useQuery({
    queryKey: ["standings", page.stage_id, version],
    queryFn: () =>
      apiGet<Standings>(`/stages/${page.stage_id}/standings${version ? `?version=${version}` : ""}`),
  });
  if (isLoading) return <Loading what="Loading the standings" />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const tabs = page.race.kind === "ONE_DAY" ? TABS.filter(([t]) => t === "result" || t === "points" || t === "mountains") : TABS;
  return (
    <>
      <div className="tabs" role="tablist">
        {tabs.map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={tab === key}
            className={tab === key ? "tab active" : "tab"}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {tab !== "result" && page.race.kind !== "ONE_DAY" && (
        <p className="muted small">After stage {page.number}.</p>
      )}
      {tab === "result" && <ResultTable rows={data.result} official={data.official} />}
      {tab === "gc" && <StandingsTable rows={data.gc} timed official={data.official} />}
      {tab === "points" && <StandingsTable rows={data.points} timed={false} official={data.official} />}
      {tab === "mountains" && (
        <StandingsTable rows={data.mountains} timed={false} official={data.official} />
      )}
      {tab === "youth" && <StandingsTable rows={data.youth} timed official={data.official} />}
      {tab === "teams" && (
        <>
          <h3>Team classification</h3>
          <TeamTable rows={data.team_gc} official={data.official} />
          <h3>Teams on the day</h3>
          <TeamTable rows={data.team_day} official={data.official} />
        </>
      )}
      <p className="muted small">
        Version {data.version}
        {data.version !== data.latest_public_version && ` · latest is ${data.latest_public_version}`}
        {data.result[0]?.time_ms ? ` · winner's time ${formatTime(data.result[0].time_ms)}` : ""}
      </p>
    </>
  );
}

function Changes({ stageId }: { stageId: number }) {
  const { data } = useQuery({
    queryKey: ["changes", stageId],
    queryFn: () => apiGet<ChangesPage>(`/stages/${stageId}/changes`),
  });
  const withChanges = (data?.bulletins ?? []).filter((b) => b.changes.length > 0);
  if (withChanges.length === 0) return null;
  return (
    <>
      <h2 className="section">What changed</h2>
      <ul className="changes">
        {withChanges.map((b) =>
          b.changes.map((c) => (
            <li key={c.correction_id}>
              <Link to={`/stages/${stageId}/bulletins/${b.number}`}>Bulletin {b.number}</Link>:{" "}
              {c.reason}{" "}
              <span className="muted">
                ({c.role?.toLowerCase()}
                {c.stage_number && c.stage_number !== data?.number ? `, stage ${c.stage_number}` : ""})
              </span>
            </li>
          )),
        )}
      </ul>
    </>
  );
}

export function Stage() {
  const { id } = useParams();
  const stageId = Number(id);
  const [params] = useSearchParams();
  const pinned = params.get("version");
  const live = useStageLive(stageId);
  const { data: page, error, isLoading } = useQuery({
    queryKey: ["stage", stageId],
    queryFn: () => apiGet<StagePage>(`/stages/${stageId}`),
  });
  if (isLoading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!page) return null;
  const stageIds = Object.fromEntries(page.edition_stages.map((s) => [s.number, s.stage_id]));
  const oneDay = page.race.kind === "ONE_DAY";
  const hasResult = ["PROVISIONAL", "OFFICIAL", "UNDER_REVIEW"].includes(page.status) && page.version;

  return (
    <section>
      <p className="crumbs">
        <Link to="/">Races</Link> › <Link to={`/editions/${page.edition_id}`}>{page.race.name} {page.race.year}</Link>
      </p>
      <div className="title-row">
        <h1>
          {oneDay ? "" : `Stage ${page.number}: `}
          {page.start_place} – {page.finish_place}
        </h1>
        <StatusBadge status={page.status} />
      </div>
      <p className="muted">
        {formatDate(page.date)} · {page.distance_km} km · {page.stage_type.toLowerCase()}
        {page.version ? ` · version ${pinned ?? page.version}` : ""}
        {page.status === "LIVE" && (
          <span className="live-state"> · {live === "live" ? "updating live" : live === "polling" ? "checking every 5 s" : "connecting"}</span>
        )}
      </p>
      {!oneDay && (
        <nav className="stage-picker" aria-label="Stages of this race">
          {page.edition_stages.map((s) => (
            <Link
              key={s.stage_id}
              to={`/stages/${s.stage_id}`}
              className={s.stage_id === page.stage_id ? "current" : undefined}
              aria-current={s.stage_id === page.stage_id ? "page" : undefined}
              title={s.status.toLowerCase()}
            >
              {s.number}
            </Link>
          ))}
        </nav>
      )}
      <VersionNotice
        stageNumbers={page.notice.under_review_stage_numbers}
        thisStage={page.number}
        version={page.version}
        stageIds={stageIds}
      />
      {page.status === "CANCELLED" && <p className="notice">Cancelled: {page.cancel_reason}</p>}
      {page.status === "SCHEDULED" && <p className="muted">Not started yet.</p>}
      {page.status === "LIVE" && <LiveView page={page} />}
      {hasResult && <Results page={page} version={pinned ? Number(pinned) : null} />}
      {page.bulletins.length > 0 && (
        <p className="bulletin-links">
          Official bulletins:{" "}
          {page.bulletins.map((n) => (
            <Link key={n} to={`/stages/${page.stage_id}/bulletins/${n}`}>
              No. {n}
            </Link>
          ))}
        </p>
      )}
      <Changes stageId={page.stage_id} />
    </section>
  );
}
