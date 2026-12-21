import { useQueries, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";

import { apiGet } from "../api/client";
import type { CalendarEntry, EditionPage } from "../api/types";
import { ErrorBox, Loading } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { formatDate } from "../lib/time";
import { RaceCard } from "./Calendar";

const FILTERS = [
  ["all", "All races"],
  ["racing", "On the road"],
  ["upcoming", "Coming up"],
  ["completed", "Completed"],
  ["stages", "Stages"],
] as const;
type Show = (typeof FILTERS)[number][0];

function matches(show: Show, e: CalendarEntry): boolean {
  switch (show) {
    case "racing":
      return e.live || e.status === "ACTIVE";
    case "upcoming":
      return e.status === "READY" && !e.live;
    case "completed":
      return e.status === "COMPLETED";
    default:
      return true;
  }
}

/** Every stage of every race, one list, newest race first. */
function AllStages({ editions }: { editions: CalendarEntry[] }) {
  const pages = useQueries({
    queries: editions.map((e) => ({
      queryKey: ["edition", String(e.id)],
      queryFn: () => apiGet<EditionPage>(`/editions/${e.id}`),
    })),
  });
  if (pages.some((p) => p.isLoading)) return <Loading what="Loading the stages" />;
  return (
    <>
      {pages.map((p, i) =>
        p.data ? (
          <section key={editions[i].id} className="home-section">
            <div className="home-section-head">
              <h2>
                {p.data.race.name} {p.data.year}
              </h2>
            </div>
            <ol className="stage-list">
              {p.data.stages.map((s) => (
                <li key={s.stage_id}>
                  <Link to={`/stages/${s.stage_id}`} className="stage-row">
                    <span className="stage-no">{p.data.race.kind === "ONE_DAY" ? "" : s.number}</span>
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
          </section>
        ) : null,
      )}
    </>
  );
}

/** The calendar as a filtered list: all, on the road, coming up, completed, or every stage. */
export function Races() {
  const [params] = useSearchParams();
  const asked = params.get("show") as Show | null;
  const show: Show = FILTERS.some(([k]) => k === asked) ? (asked as Show) : "all";
  const { data, error, isLoading } = useQuery({
    queryKey: ["editions"],
    queryFn: () => apiGet<CalendarEntry[]>("/editions"),
  });
  if (isLoading) return <Loading what="Loading the races" />;
  if (error) return <ErrorBox error={error} />;
  const editions = data ?? [];
  const shown = editions.filter((e) => matches(show, e));
  const count = (k: Show) => (k === "stages" ? editions.reduce((n, e) => n + e.stages, 0) : editions.filter((e) => matches(k, e)).length);

  return (
    <div className="races-page">
      <p className="crumbs">
        <Link to="/">Home</Link>
      </p>
      <h1>{FILTERS.find(([k]) => k === show)?.[1]}</h1>
      <nav className="filters" aria-label="Filter the races">
        {FILTERS.map(([key, label]) => (
          <Link
            key={key}
            to={`/races?show=${key}`}
            className={key === show ? "current" : undefined}
            aria-current={key === show ? "page" : undefined}
          >
            {label}
            <b>{count(key)}</b>
          </Link>
        ))}
      </nav>
      {show === "stages" ? (
        <AllStages editions={editions} />
      ) : shown.length === 0 ? (
        <p className="muted">No races here yet.</p>
      ) : (
        <ul className="race-grid">
          {shown.map((e) => (
            <RaceCard key={e.id} e={e} />
          ))}
        </ul>
      )}
    </div>
  );
}
