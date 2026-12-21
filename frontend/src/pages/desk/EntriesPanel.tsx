import { useState } from "react";

import { errorText } from "../../api/client";
import { describeEvent } from "./describe";
import type { DeskEvent, EventBody } from "./types";

type Correct = (voidSeqs: number[], events: EventBody[], reason: string) => Promise<void>;

/** Turns a recorded event back into an editable replacement. */
function replacementOf(e: DeskEvent): EventBody {
  const p = e.payload as Record<string, unknown>;
  const body: EventBody = { kind: e.kind, bibs: [...e.bibs] };
  if (typeof p.place === "number") body.place = p.place;
  if (typeof p.time_ms === "number") body.time = String(p.time_ms);
  if (typeof p.checkpoint_id === "number") body.checkpoint_id = p.checkpoint_id;
  if (typeof p.status === "string") body.status = p.status;
  if (typeof p.incident === "string") body.incident = p.incident;
  if (typeof p.km === "number") body.km = p.km;
  return body;
}

function msToText(ms: number): string {
  const h = Math.floor(ms / 3_600_000);
  const m = Math.floor((ms % 3_600_000) / 60_000);
  const s = Math.floor((ms % 60_000) / 1000);
  const f = ms % 1000;
  return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}.${String(f).padStart(3, "0")}`;
}

export function CorrectionDialog({
  events,
  onCancel,
  onCorrect,
}: {
  events: DeskEvent[];
  onCancel: () => void;
  onCorrect: Correct;
}) {
  const [replacements, setReplacements] = useState<EventBody[]>(() =>
    events
      .filter((e) => ["FINISH", "PASSAGE", "ABANDON", "INCIDENT"].includes(e.kind))
      .map((e) => {
        const r = replacementOf(e);
        if (r.time) r.time = msToText(Number(r.time));
        return r;
      }),
  );
  const [keep, setKeep] = useState<boolean[]>(() => replacements.map(() => true));
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function edit(i: number, change: Partial<EventBody>) {
    setReplacements((all) => all.map((r, j) => (i === j ? { ...r, ...change } : r)));
  }

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await onCorrect(
        events.map((e) => e.seq),
        replacements.filter((_, i) => keep[i]),
        reason.trim(),
      );
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="dialog-back" role="dialog" aria-modal="true" aria-labelledby="correction-title">
      <div className="dialog">
        <h2 id="correction-title">Correct {events.length === 1 ? "an entry" : `${events.length} entries`}</h2>
        <p className="muted small">
          The old entries stay in the log, struck through. The replacements below take their place. Untick one to
          remove it without a replacement.
        </p>
        {replacements.length === 0 && <p className="muted">These entries are voided with no replacement.</p>}
        {replacements.map((r, i) => (
          <div key={i} className="row">
            <label className="field" style={{ flex: "0 0 auto" }}>
              Keep
              <input
                type="checkbox"
                checked={keep[i]}
                onChange={(e) => setKeep((k) => k.map((v, j) => (j === i ? e.target.checked : v)))}
              />
            </label>
            <label className="field">
              {r.kind.toLowerCase()} · bibs
              <input
                value={r.bibs.join(" ")}
                onChange={(e) => edit(i, { bibs: e.target.value.split(/[\s,]+/).filter(Boolean).map(Number) })}
              />
            </label>
            {r.place !== undefined && (
              <label className="field">
                Place
                <input value={r.place} onChange={(e) => edit(i, { place: Number(e.target.value) })} />
              </label>
            )}
            {r.time !== undefined && (
              <label className="field">
                Time
                <input value={r.time} onChange={(e) => edit(i, { time: e.target.value })} />
              </label>
            )}
            {r.status !== undefined && (
              <label className="field">
                Status
                <select value={r.status} onChange={(e) => edit(i, { status: e.target.value })}>
                  <option>DNF</option>
                  <option>DNS</option>
                </select>
              </label>
            )}
            {r.km !== undefined && (
              <label className="field">
                Km
                <input value={r.km} onChange={(e) => edit(i, { km: Number(e.target.value) })} />
              </label>
            )}
          </div>
        ))}
        <label className="field">
          Reason (required, shown in the next bulletin)
          <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="toolbar">
          <button type="button" className="primary" disabled={busy || !reason.trim()} onClick={submit}>
            Save the correction
          </button>
          <button type="button" className="secondary" onClick={onCancel}>
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}

/** The event log, newest first. Select entries to correct them. */
export function EntriesPanel({
  events,
  canCorrect,
  checkpointName,
  onCorrect,
}: {
  events: DeskEvent[];
  canCorrect: boolean;
  checkpointName: (id: number) => string;
  onCorrect: Correct;
}) {
  const [selected, setSelected] = useState<number[]>([]);
  const [open, setOpen] = useState(false);
  const [limit, setLimit] = useState(60);
  const rows = [...events].reverse();
  const chosen = events.filter((e) => selected.includes(e.seq));

  return (
    <section className="panel" aria-labelledby="entries-title">
      <h2 id="entries-title">Entries ({events.filter((e) => !e.voided && e.kind !== "VOID").length})</h2>
      {canCorrect && (
        <div className="toolbar">
          <button
            type="button"
            className="secondary"
            disabled={selected.length === 0}
            onClick={() => setOpen(true)}
          >
            Correct {selected.length > 0 ? `${selected.length} selected` : "selected"}
          </button>
          {selected.length > 0 && (
            <button type="button" className="linklike" onClick={() => setSelected([])}>
              Clear selection
            </button>
          )}
        </div>
      )}
      <div className="table-wrap">
        <table className="grid">
          <thead>
            <tr>
              {canCorrect && <th aria-label="Select" />}
              <th className="num">#</th>
              <th>Entry</th>
              <th className="hide-sm">By</th>
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, limit).map((e) => (
              <tr key={e.seq} className={e.voided ? "voided" : undefined}>
                {canCorrect && (
                  <td>
                    {!e.voided && e.kind !== "VOID" && (
                      <input
                        type="checkbox"
                        aria-label={`Select entry ${e.seq}`}
                        checked={selected.includes(e.seq)}
                        onChange={(ev) =>
                          setSelected((s) => (ev.target.checked ? [...s, e.seq] : s.filter((x) => x !== e.seq)))
                        }
                      />
                    )}
                  </td>
                )}
                <td className="num">{e.seq}</td>
                <td>
                  {describeEvent(e, checkpointName)}
                  {e.reason && <div className="muted small">Reason: {e.reason}</div>}
                </td>
                <td className="hide-sm muted small">
                  {e.author_name ?? "simulator"}
                  {e.author_role ? ` (${e.author_role.toLowerCase()})` : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > limit && (
        <button type="button" className="linklike" onClick={() => setLimit((l) => l + 200)}>
          Show older entries
        </button>
      )}
      {open && (
        <CorrectionDialog
          events={chosen}
          onCancel={() => setOpen(false)}
          onCorrect={async (voids, replacements, reason) => {
            await onCorrect(voids, replacements, reason);
            setOpen(false);
            setSelected([]);
          }}
        />
      )}
    </section>
  );
}
