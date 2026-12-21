import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, NavLink, useParams } from "react-router-dom";

import { apiGet, apiSend, errorText } from "../../api/client";
import { ErrorBox, Loading } from "../../components/Layout";
import { StatusBadge } from "../../components/StatusBadge";
import { RulesForm } from "./RulesForm";
import { StagesStep } from "./StagesStep";
import { StartListStep } from "./StartListStep";
import type { SetupPage, StageSpec, StartListPreview } from "./types";

const STEPS = [
  ["race", "Race and rules"],
  ["stages", "Stages"],
  ["start-list", "Start list"],
  ["ready", "Ready"],
] as const;

/** Race name and the rules; the organiser can change the rules until the race starts. */
function RaceStep({
  page,
  locked,
  save,
}: {
  page: SetupPage;
  locked: boolean;
  save: (changes: Record<string, unknown>) => Promise<void>;
}) {
  return (
    <section className="panel">
      <h2>
        {page.race.name} {page.year}
      </h2>
      <p className="muted">
        {page.race.kind === "ONE_DAY" ? "One-day race" : "Stage race"} · {page.race.country}
      </p>
      {page.status === "READY" && (
        <p className="notice">Changing the rules takes the race off the public calendar until you mark it ready again.</p>
      )}
      {locked && <p className="notice">The race has started: the rules are locked.</p>}
      <RulesForm settings={page.settings} locked={locked} oneDay={page.race.kind === "ONE_DAY"} save={save} />
    </section>
  );
}

function ReadyStep({ page, onDone }: { page: SetupPage; onDone: () => Promise<void> }) {
  const [error, setError] = useState<string | null>(null);
  async function act(path: string) {
    setError(null);
    try {
      await apiSend("POST", `/editions/${page.id}/${path}`);
      await onDone();
    } catch (e) {
      setError(errorText(e));
    }
  }
  return (
    <section className="panel">
      <h2>Ready</h2>
      {page.status === "DRAFT" &&
        (page.missing_for_ready.length > 0 ? (
          <>
            <p>Still missing:</p>
            <ul>
              {page.missing_for_ready.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
          </>
        ) : (
          <p>
            Everything is in place. Marking it ready shows the race on the public calendar and locks the stages and
            the start list.
          </p>
        ))}
      {page.status === "DRAFT" && (
        <button
          type="button"
          className="primary"
          disabled={page.missing_for_ready.length > 0}
          onClick={() => act("ready")}
        >
          Mark it ready
        </button>
      )}
      {(page.status === "READY" || page.status === "ACTIVE") && (
        <p>
          The race is on the public calendar. Run it from the <Link to="/staff">race office</Link>.
        </p>
      )}
      {page.next_step === "archive" && (
        <>
          <p>Every stage is official or cancelled.</p>
          <button type="button" className="secondary" onClick={() => act("archive")}>
            Archive the edition
          </button>
        </>
      )}
      {page.status === "COMPLETED" && <p>This edition is archived.</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

/** Set-up of one edition, one step per page. */
export function Setup() {
  const { id, step = "race" } = useParams();
  const editionId = Number(id);
  const client = useQueryClient();
  const { data: page, error, isLoading } = useQuery({
    queryKey: ["setup", editionId],
    queryFn: () => apiGet<SetupPage>(`/editions/${editionId}/setup`),
  });
  async function refresh() {
    await client.invalidateQueries({ queryKey: ["setup", editionId] });
    await client.invalidateQueries({ queryKey: ["my-races"] });
  }
  if (isLoading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!page) return null;
  const locked = page.status === "ACTIVE" || page.status === "COMPLETED";

  return (
    <section>
      <p className="crumbs">
        <Link to="/staff">Race office</Link>
      </p>
      <div className="title-row">
        <h1>
          Set-up: {page.race.name} {page.year}
        </h1>
        <StatusBadge status={page.status} />
      </div>
      <nav aria-label="Set-up steps">
        <ol className="steps">
          {STEPS.map(([key, name], i) => (
            <li key={key}>
              <NavLink to={`/staff/editions/${editionId}/setup/${key}`} className={step === key ? "current" : undefined}>
                {i + 1}. {name}
              </NavLink>
            </li>
          ))}
        </ol>
      </nav>
      {step === "race" && (
        <RaceStep
          page={page}
          locked={locked}
          save={async (settings) => {
            await apiSend("PATCH", `/editions/${editionId}`, { settings });
            await refresh();
          }}
        />
      )}
      {step === "stages" && (
        <StagesStep
          key={page.stages.map((s) => s.id).join(",")}
          page={page}
          locked={locked}
          save={async (stages: StageSpec[]) => {
            await apiSend("PUT", `/editions/${editionId}/stages`, stages);
            await refresh();
          }}
        />
      )}
      {step === "start-list" && (
        <StartListStep
          page={page}
          locked={locked}
          check={(text) => apiSend<StartListPreview>("POST", `/editions/${editionId}/start-list/preview`, { text })}
          save={async (text) => {
            await apiSend("PUT", `/editions/${editionId}/start-list`, { text });
            await refresh();
          }}
        />
      )}
      {step === "ready" && <ReadyStep page={page} onDone={refresh} />}
    </section>
  );
}
