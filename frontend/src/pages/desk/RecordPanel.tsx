import { useState, type FormEvent } from "react";

import { ApiError, errorText, type RowError } from "../../api/client";
import type { Console, EventBody } from "./types";

type Send = (body: { events?: EventBody[]; paste?: unknown; reason?: string }) => Promise<void>;

function bibsOf(text: string): number[] {
  return text
    .split(/[\s,]+/)
    .filter(Boolean)
    .map(Number);
}

/** Finishes, passages, abandons and incidents by bib, one at a time or pasted as a list. */
export function RecordPanel({ console: c, onSend }: { console: Console; onSend: Send }) {
  const itt = c.stage.stage_type === "ITT";
  const [form, setForm] = useState("finish");
  const [bibs, setBibs] = useState("");
  const [place, setPlace] = useState("");
  const [time, setTime] = useState("");
  const [checkpoint, setCheckpoint] = useState(String(c.stage.checkpoints[0]?.id ?? ""));
  const [status, setStatus] = useState("DNF");
  const [km, setKm] = useState("");
  const [paste, setPaste] = useState("");
  const [pasteKind, setPasteKind] = useState("FINISH");
  const [error, setError] = useState<string | null>(null);
  const [rows, setRows] = useState<RowError[]>([]);
  const [done, setDone] = useState<string | null>(null);

  async function run(body: Parameters<Send>[0], what: string) {
    setError(null);
    setRows([]);
    setDone(null);
    try {
      await onSend(body);
      setDone(what);
      return true;
    } catch (e) {
      setError(errorText(e));
      if (e instanceof ApiError && e.rows) setRows(e.rows);
      return false;
    }
  }

  async function single(event: FormEvent) {
    event.preventDefault();
    const b = bibsOf(bibs);
    let body: EventBody;
    if (form === "finish") {
      body = { kind: "FINISH", bibs: b, time };
      if (!itt) body.place = Number(place);
    } else if (form === "passage") {
      body = { kind: "PASSAGE", bibs: b, place: Number(place), checkpoint_id: Number(checkpoint) };
      if (time) body.time = time;
    } else if (form === "abandon") {
      body = { kind: "ABANDON", bibs: b, status };
    } else {
      body = { kind: "INCIDENT", bibs: b, incident: "CRASH", km: Number(km) };
    }
    if (await run({ events: [body] }, "Recorded.")) {
      setBibs("");
      setTime("");
      if (place) setPlace(String(Number(place) + 1));
    }
  }

  async function pasted(event: FormEvent) {
    event.preventDefault();
    const body = {
      paste: {
        kind: pasteKind,
        text: paste,
        checkpoint_id: pasteKind === "PASSAGE" ? Number(checkpoint) : undefined,
      },
    };
    if (await run(body, "The whole list was recorded.")) setPaste("");
  }

  return (
    <section className="panel" aria-labelledby="record-title">
      <h2 id="record-title">Record</h2>
      <div className="tabs" role="tablist">
        {["finish", "passage", "abandon", "incident", "paste"].map((f) => (
          <button
            key={f}
            role="tab"
            aria-selected={form === f}
            className={form === f ? "tab active" : "tab"}
            onClick={() => setForm(f)}
            disabled={f === "passage" && c.stage.checkpoints.length === 0}
          >
            {f === "paste" ? "Paste a list" : f[0].toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>

      {form !== "paste" ? (
        <form className="form" onSubmit={single}>
          <div className="row">
            <label>
              {form === "incident" ? "Bibs (one or more)" : "Bib"}
              <input value={bibs} onChange={(e) => setBibs(e.target.value)} inputMode="numeric" required />
            </label>
            {(form === "passage" || (form === "finish" && !itt)) && (
              <label>
                Place
                <input value={place} onChange={(e) => setPlace(e.target.value)} inputMode="numeric" required />
              </label>
            )}
            {(form === "finish" || form === "passage") && (
              <label>
                Time {form === "passage" && "(optional)"}
                <input
                  value={time}
                  onChange={(e) => setTime(e.target.value)}
                  placeholder="4:12:07.31"
                  required={form === "finish"}
                />
              </label>
            )}
            {form === "passage" && (
              <label>
                Where
                <select value={checkpoint} onChange={(e) => setCheckpoint(e.target.value)}>
                  {c.stage.checkpoints.map((cp) => (
                    <option key={cp.id} value={cp.id}>
                      {cp.kind === "CLIMB" ? `Climb (${cp.category})` : "Sprint"} · {cp.name} · km {cp.km}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {form === "abandon" && (
              <label>
                Status
                <select value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="DNF">Did not finish</option>
                  <option value="DNS">Did not start</option>
                </select>
              </label>
            )}
            {form === "incident" && (
              <label>
                At km
                <input value={km} onChange={(e) => setKm(e.target.value)} inputMode="decimal" required />
              </label>
            )}
            <button type="submit" className="primary">
              Record
            </button>
          </div>
        </form>
      ) : (
        <form className="form" onSubmit={pasted}>
          <div className="row">
            <label>
              What
              <select value={pasteKind} onChange={(e) => setPasteKind(e.target.value)}>
                <option value="FINISH">Finishes</option>
                {c.stage.checkpoints.length > 0 && <option value="PASSAGE">Passages</option>}
              </select>
            </label>
            {pasteKind === "PASSAGE" && (
              <label>
                Where
                <select value={checkpoint} onChange={(e) => setCheckpoint(e.target.value)}>
                  {c.stage.checkpoints.map((cp) => (
                    <option key={cp.id} value={cp.id}>
                      {cp.name} · km {cp.km}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <label>
            One rider per line:{" "}
            {pasteKind === "PASSAGE" ? "place, bib[, time]" : itt ? "bib, time" : "place, bib, time"}
            <textarea value={paste} onChange={(e) => setPaste(e.target.value)} rows={8} />
          </label>
          <p className="muted small">All or nothing: if one line is wrong, nothing is recorded and every wrong line is listed.</p>
          <button type="submit" className="primary" disabled={!paste.trim()}>
            Record the list
          </button>
        </form>
      )}
      {done && <p className="ok-box" role="status">{done}</p>}
      {error && (
        <div className="error" role="alert">
          {error}
          {rows.length > 0 && (
            <ul>
              {rows.map((r) => (
                <li key={`${r.row}-${r.message}`}>
                  Line {r.row}: {r.message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
