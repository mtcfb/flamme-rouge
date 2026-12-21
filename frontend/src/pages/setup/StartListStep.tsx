import { useState } from "react";

import { errorText } from "../../api/client";
import type { SetupPage, StartListPreview } from "./types";

const EXAMPLE = "1, Emre Kaçar, TUR, 1999-04-12, Kaçkar Mountain Club";

/** Paste the start list, check it line by line, save it only when every line is right. */
export function StartListStep({
  page,
  locked,
  check,
  save,
}: {
  page: SetupPage;
  locked: boolean;
  check: (text: string) => Promise<StartListPreview>;
  save: (text: string) => Promise<void>;
}) {
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<StartListPreview | null>(null);
  const [checkedText, setCheckedText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<number | null>(null);

  const errors = preview?.rows.filter((r) => r.error) ?? [];
  const canSave = !locked && !!preview && preview.valid && errors.length === 0 && checkedText === text;

  async function runCheck() {
    setError(null);
    setSaved(null);
    try {
      setPreview(await check(text));
      setCheckedText(text);
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function runSave() {
    setError(null);
    try {
      await save(text);
      setSaved(preview?.rows.length ?? 0);
      setText("");
      setPreview(null);
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section className="panel">
      <h2>Start list</h2>
      <p className="muted">
        {page.entries.length > 0
          ? `${page.entries.length} riders saved. Saving a new list replaces them.`
          : "No riders yet."}{" "}
        One rider per line: <code>bib, rider, nationality, birth date, team</code>, for example{" "}
        <code>{EXAMPLE}</code>. Pasting from a spreadsheet works too.
      </p>
      {locked && <p className="notice">The race has started: the start list is locked.</p>}
      {!locked && page.status === "READY" && (
        <p className="notice">Saving a new list takes the race off the public calendar until you mark it ready again.</p>
      )}
      <label className="field">
        Riders
        <textarea rows={10} value={text} onChange={(e) => setText(e.target.value)} disabled={locked} />
      </label>
      <div className="toolbar">
        <button type="button" className="secondary" disabled={locked || !text.trim()} onClick={runCheck}>
          Check the list
        </button>
        <button type="button" className="primary" disabled={!canSave} onClick={runSave}>
          Save the start list
        </button>
      </div>
      {preview && checkedText !== text && <p className="muted small">The list changed since the check: check it again.</p>}
      {saved !== null && (
        <p className="ok-box" role="status">
          Saved {saved} riders.
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {preview && (
        <>
          <p role="status">
            {errors.length === 0
              ? `${preview.rows.length} riders, every line is right.`
              : `${errors.length} of ${preview.rows.length} lines need fixing; nothing can be saved yet.`}
          </p>
          <div className="table-wrap">
            <table className="grid">
              <thead>
                <tr>
                  <th className="num">Line</th>
                  <th className="num">Bib</th>
                  <th>Rider</th>
                  <th className="hide-sm">Born</th>
                  <th>Team</th>
                  <th>Problem</th>
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((r) => (
                  <tr key={r.row} className={r.error ? "err-row" : undefined}>
                    <td className="num">{r.row}</td>
                    <td className="num">{r.bib}</td>
                    <td>
                      {r.name} {r.nationality && <span className="muted">({r.nationality})</span>}
                    </td>
                    <td className="hide-sm">{r.birth_date}</td>
                    <td>{r.team}</td>
                    <td>{r.error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
