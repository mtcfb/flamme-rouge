import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { useAuth } from "../../api/auth";
import { apiGet } from "../../api/client";
import type { EditionStatus, StageStatus } from "../../api/types";
import { ErrorBox, Loading } from "../../components/Layout";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate } from "../../lib/time";

export type MyRace = {
  id: number;
  organisation_id: number;
  organisation_name: string;
  name: string;
  country: string;
  kind: "STAGE_RACE" | "ONE_DAY";
  editions: {
    id: number;
    year: number;
    status: EditionStatus;
    next_step: string | null;
    stages: { id: number; number: number; date: string; status: StageStatus }[];
  }[];
};

const NEXT_STEP: Record<string, [string, string]> = {
  stages: ["stages", "Add the stages"],
  start_list: ["start-list", "Add the start list"],
  ready: ["ready", "Mark it ready"],
  archive: ["ready", "Archive the edition"],
};

/** The race office: my races, each edition's next set-up step, and a desk link per stage. */
export function StaffHome() {
  const { user, roles } = useAuth();
  const { data, error, isLoading } = useQuery({
    queryKey: ["my-races"],
    queryFn: () => apiGet<MyRace[]>("/races"),
  });
  if (isLoading) return <Loading what="Loading your races" />;
  if (error) return <ErrorBox error={error} />;
  const organiserOf = (user?.memberships ?? []).filter((m) => m.role === "ORGANISER");

  return (
    <section>
      <div className="title-row">
        <h1>Race office</h1>
      </div>
      <p className="lede">
        {user?.display_name}:{" "}
        {(user?.memberships ?? []).map((m) => `${m.role.toLowerCase()} at ${m.organisation_name}`).join(", ")}
      </p>
      {organiserOf.length > 0 && (
        <p>
          <Link to="/staff/races/new">New race</Link>
        </p>
      )}
      {(data ?? []).map((race) => (
        <div key={race.id} className="panel">
          <h2>
            {race.name} <span className="muted small">{race.organisation_name}</span>
          </h2>
          {race.editions.length === 0 && <p className="muted">No editions yet.</p>}
          {race.editions.map((e) => {
            const organiser = roles(race.organisation_id).has("ORGANISER");
            const next = e.next_step ? NEXT_STEP[e.next_step] : undefined;
            return (
              <div key={e.id}>
                <h3>
                  {e.year} <StatusBadge status={e.status} />
                </h3>
                <div className="toolbar">
                  {organiser && next && (
                    <Link to={`/staff/editions/${e.id}/setup/${next[0]}`}>
                      <button className="primary" type="button">
                        {next[1]}
                      </button>
                    </Link>
                  )}
                  {organiser && (
                    <Link to={`/staff/editions/${e.id}/setup/race`}>Set-up</Link>
                  )}
                  {e.status !== "DRAFT" && <Link to={`/editions/${e.id}`}>Public page</Link>}
                </div>
                {e.stages.length > 0 && e.status !== "DRAFT" && (
                  <ul className="stage-list">
                    {e.stages.map((s) => (
                      <li key={s.id}>
                        <Link to={`/staff/stages/${s.id}`} className="stage-row">
                          <span className="stage-no">{race.kind === "ONE_DAY" ? "" : s.number}</span>
                          <span className="stage-main">
                            <strong>Race desk</strong>
                            <span className="muted">{formatDate(s.date)}</span>
                          </span>
                          <span className="stage-side">
                            <StatusBadge status={s.status} />
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            );
          })}
        </div>
      ))}
    </section>
  );
}
