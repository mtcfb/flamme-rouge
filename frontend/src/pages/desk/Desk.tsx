import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { apiGet, apiSend, errorText } from "../../api/client";
import { ErrorBox, Loading } from "../../components/Layout";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate } from "../../lib/time";
import { ChecksPanel } from "./ChecksPanel";
import { EntriesPanel } from "./EntriesPanel";
import { JuryActions } from "./JuryActions";
import { PublishPanel } from "./PublishPanel";
import { RecordPanel } from "./RecordPanel";
import type { Console, EventBody, PublishPreview } from "./types";

/** The race desk: one page for the timekeeper and the jury, panels shown by role and status. */
export function Desk() {
  const { id } = useParams();
  const stageId = Number(id);
  const client = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const { data: c, error: loadError, isLoading } = useQuery({
    queryKey: ["console", stageId],
    queryFn: () => apiGet<Console>(`/stages/${stageId}/console`),
    refetchInterval: (q) => (q.state.data?.simulation.running || q.state.data?.status === "LIVE" ? 2000 : false),
  });
  const showPublish = !!c && (c.status === "PROVISIONAL" || c.status === "UNDER_REVIEW");
  const { data: preview } = useQuery({
    queryKey: ["publish-preview", stageId, c?.version],
    queryFn: () => apiGet<PublishPreview>(`/stages/${stageId}/publish-preview`),
    enabled: showPublish,
  });

  async function refresh() {
    await client.invalidateQueries({ queryKey: ["console", stageId] });
    await client.invalidateQueries({ queryKey: ["publish-preview", stageId] });
  }

  async function action(fn: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
      await refresh();
    }
  }

  /** Sends and refreshes; the caller shows its own errors. */
  async function send(path: string, body: unknown) {
    try {
      await apiSend("POST", path, body);
    } finally {
      await refresh();
    }
  }

  if (isLoading) return <Loading what="Opening the race desk" />;
  if (loadError) return <ErrorBox error={loadError} />;
  if (!c) return null;

  const s = c.stage;
  const a = c.allowed;
  const checkpointName = (cp: number) => s.checkpoints.find((x) => x.id === cp)?.name ?? `checkpoint ${cp}`;
  const sim = c.simulation;

  return (
    <section>
      <p className="crumbs">
        <Link to="/staff">Race office</Link> · <Link to={`/stages/${s.id}`}>Public page</Link>
      </p>
      <div className="title-row">
        <h1>
          Stage {s.number}: {s.start_place} – {s.finish_place}
        </h1>
        <StatusBadge status={c.status} />
      </div>
      <p className="muted">
        {formatDate(s.date)} · {s.distance_km} km · {s.stage_type.toLowerCase()}
        {s.summit_finish ? " · summit finish" : ` · protected final ${s.protected_km} km`} · version{" "}
        {c.version ?? "–"} · public sees {c.public_version ? `version ${c.public_version}` : "nothing yet"} ·{" "}
        {c.starters.length} starters
      </p>

      <div className="toolbar">
        {a.start && c.status === "SCHEDULED" && (
          <button className="primary" disabled={busy} onClick={() => action(() => apiSend("POST", `/stages/${stageId}/start`))}>
            Start the stage
          </button>
        )}
        {((a.start && c.status === "SCHEDULED") || (a.record && c.status === "LIVE")) && !sim.running && (
          <>
            <button
              className="secondary"
              disabled={busy}
              onClick={() => action(() => apiSend("POST", `/stages/${stageId}/simulation`, { finish_now: false }))}
            >
              Simulate the race (about 3 min)
            </button>
            <button
              className="secondary"
              disabled={busy}
              onClick={() => action(() => apiSend("POST", `/stages/${stageId}/simulation`, { finish_now: true }))}
            >
              Simulate: finish now
            </button>
          </>
        )}
        {sim.running && (
          <button className="secondary" disabled={busy} onClick={() => action(() => apiSend("DELETE", `/stages/${stageId}/simulation`))}>
            Stop the simulation ({sim.done ?? 0}/{sim.steps ?? "?"})
          </button>
        )}
        {a.close && c.status === "LIVE" && (
          <button
            className="danger"
            disabled={busy || sim.running}
            onClick={() => action(() => apiSend("POST", `/stages/${stageId}/close`, { expected_version: c.version }))}
          >
            Close the finish
          </button>
        )}
      </div>
      <p className="muted small">
        <a href="/simulator-preview.html" target="_blank" rel="noreferrer">
          How the simulator plays a stage (draft preview, redesigned in phase 2)
        </a>
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {a.cancel && (
        <details className="panel">
          <summary>Cancel this stage</summary>
          <p className="muted small">
            A cancelled stage is shown as cancelled with your reason, and the race goes on without it.
          </p>
          <label className="field">
            Reason (required, shown to the public)
            <textarea rows={2} value={cancelReason} onChange={(e) => setCancelReason(e.target.value)} />
          </label>
          <button
            type="button"
            className="danger"
            disabled={busy || !cancelReason.trim() || sim.running}
            onClick={() => action(() => apiSend("POST", `/stages/${stageId}/cancel`, { reason: cancelReason.trim() }))}
          >
            Cancel stage {s.number}
          </button>
        </details>
      )}
      {c.status === "CANCELLED" && (
        <p className="notice">Cancelled{s.cancel_reason ? `: ${s.cancel_reason}` : ""}.</p>
      )}

      <div className="desk">
        <div>
          {a.record && c.status === "LIVE" && (
            <RecordPanel console={c} onSend={(body) => send(`/stages/${stageId}/events`, body)} />
          )}
          <EntriesPanel
            events={c.events}
            canCorrect={a.correct}
            checkpointName={checkpointName}
            onCorrect={(void_seqs, events, reason) =>
              send(`/stages/${stageId}/corrections`, { void_seqs, events, reason })
            }
          />
        </div>
        <div>
          {c.status !== "SCHEDULED" && c.status !== "CANCELLED" && (
            <ChecksPanel
              checks={c.checks}
              canDecide={a.decide}
              onAnswer={(event: EventBody, reason) => send(`/stages/${stageId}/events`, { events: [event], reason })}
            />
          )}
          {a.decide && c.status !== "SCHEDULED" && c.status !== "CANCELLED" && (
            <JuryActions onSend={(events, reason) => send(`/stages/${stageId}/events`, { events, reason })} />
          )}
          {showPublish && preview && (
            <PublishPanel
              preview={preview}
              canPublish={a.publish}
              onPublish={() => send(`/stages/${stageId}/publish`, { expected_version: c.version })}
            />
          )}
          {c.status === "OFFICIAL" && (
            <section className="panel">
              <h2>Published</h2>
              <p className="muted">
                The public sees version {c.public_version}. A correction from here opens a new version that needs a new
                bulletin.
              </p>
            </section>
          )}
        </div>
      </div>
    </section>
  );
}
