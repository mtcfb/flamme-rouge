import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { apiGet } from "../api/client";
import type { CalendarEntry } from "../api/types";
import { ErrorBox, Loading } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { formatDate } from "../lib/time";

/** Every race that is ready or later, stage races and one-day races together, newest first. */
export function Calendar() {
  const { data, error, isLoading } = useQuery({
    queryKey: ["editions"],
    queryFn: () => apiGet<CalendarEntry[]>("/editions"),
  });
  if (isLoading) return <Loading what="Loading the calendar" />;
  if (error) return <ErrorBox error={error} />;
  const editions = data ?? [];
  return (
    <section>
      <h1>Races</h1>
      <p className="lede">Results the jury has published, and races running now.</p>
      {editions.length === 0 && <p className="muted">No races yet.</p>}
      <ul className="cards">
        {editions.map((e) => (
          <li key={e.id}>
            <Link to={`/editions/${e.id}`} className="card">
              <div className="card-head">
                <h2>
                  {e.race.name} {e.year}
                </h2>
                {e.live ? <StatusBadge status="LIVE" /> : <StatusBadge status={e.status} />}
              </div>
              <p className="muted">
                {e.race.kind === "ONE_DAY" ? "One-day race" : `Stage race · ${e.stages} stages`} ·{" "}
                {e.race.country}
                {e.first_date && (
                  <>
                    {" "}
                    · {formatDate(e.first_date)}
                    {e.last_date && e.last_date !== e.first_date && ` – ${formatDate(e.last_date)}`}
                  </>
                )}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
