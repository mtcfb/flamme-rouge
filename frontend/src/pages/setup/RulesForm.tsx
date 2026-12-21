import { useState } from "react";

import { errorText } from "../../api/client";

type Rules = {
  finish_bonuses_s: number[];
  sprint_bonuses_s: number[];
  finish_points: Record<string, number[]>;
  sprint_points: number[];
  climb_points: Record<string, number[]>;
  time_limit_pct: Record<string, number>;
  youth_born_on_or_after: string;
  use_points: boolean;
  use_mountains: boolean;
  use_youth: boolean;
};

const asText = (list: number[]) => list.join(", ");
const asList = (text: string) =>
  text
    .split(/[\s,]+/)
    .filter(Boolean)
    .map(Number);

function ListField({ label, value, onChange }: { label: string; value: number[]; onChange: (v: number[]) => void }) {
  const [text, setText] = useState(asText(value));
  return (
    <label className="field">
      {label}
      <input
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          onChange(asList(e.target.value));
        }}
      />
    </label>
  );
}

/** The edition's rule settings, from the template and changeable by the organiser until the race starts. */
export function RulesForm({
  settings,
  locked,
  oneDay,
  save,
}: {
  settings: Record<string, unknown>;
  locked: boolean;
  oneDay: boolean;
  save: (changes: Partial<Rules>) => Promise<void>;
}) {
  const [rules, setRules] = useState(settings as unknown as Rules);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const set = (change: Partial<Rules>) => {
    setSaved(false);
    setRules((r) => ({ ...r, ...change }));
  };
  const bad = (list: number[]) => list.some((n) => !Number.isFinite(n) || n < 0);

  async function submit() {
    setError(null);
    setSaved(false);
    try {
      await save(rules);
      setSaved(true);
    } catch (e) {
      setError(errorText(e));
    }
  }

  const problems =
    bad(rules.finish_bonuses_s) ||
    bad(rules.sprint_bonuses_s) ||
    bad(rules.sprint_points) ||
    Object.values(rules.finish_points).some(bad) ||
    Object.values(rules.climb_points).some(bad) ||
    Object.values(rules.time_limit_pct).some((n) => !Number.isFinite(n) || n < 0);

  return (
    <fieldset disabled={locked} style={{ border: 0, padding: 0, margin: 0 }}>
      <h3>Rules</h3>
      <p className="muted small">
        Start from the standard template. Numbers are separated by commas, first place first.
        {!oneDay && " Rules lock when the first stage starts."}
      </p>
      <div className="row">
        <ListField label="Finish bonus seconds" value={rules.finish_bonuses_s} onChange={(v) => set({ finish_bonuses_s: v })} />
        <ListField label="Sprint bonus seconds" value={rules.sprint_bonuses_s} onChange={(v) => set({ sprint_bonuses_s: v })} />
      </div>
      <h3>Time limit (% of the winner's time)</h3>
      <div className="row">
        {Object.entries(rules.time_limit_pct).map(([type, pct]) => (
          <label className="field" key={type}>
            {type === "ITT" ? "Time trial" : type[0] + type.slice(1).toLowerCase()}
            <input
              inputMode="numeric"
              value={pct}
              onChange={(e) => set({ time_limit_pct: { ...rules.time_limit_pct, [type]: Number(e.target.value) } })}
            />
          </label>
        ))}
      </div>
      <h3>Classifications</h3>
      <div className="row">
        <label className="field" style={{ flex: "0 0 auto" }}>
          <span>
            <input type="checkbox" checked={rules.use_points} onChange={(e) => set({ use_points: e.target.checked })} />{" "}
            Points
          </span>
        </label>
        <label className="field" style={{ flex: "0 0 auto" }}>
          <span>
            <input
              type="checkbox"
              checked={rules.use_mountains}
              onChange={(e) => set({ use_mountains: e.target.checked })}
            />{" "}
            Mountains
          </span>
        </label>
        <label className="field" style={{ flex: "0 0 auto" }}>
          <span>
            <input type="checkbox" checked={rules.use_youth} onChange={(e) => set({ use_youth: e.target.checked })} />{" "}
            Youth
          </span>
        </label>
        {rules.use_youth && (
          <label className="field">
            Youth: born on or after
            <input
              type="date"
              value={rules.youth_born_on_or_after}
              onChange={(e) => set({ youth_born_on_or_after: e.target.value })}
            />
          </label>
        )}
      </div>
      <details>
        <summary>Points scales</summary>
        {Object.entries(rules.finish_points).map(([type, list]) => (
          <ListField
            key={type}
            label={`Finish points, ${type.toLowerCase()}`}
            value={list}
            onChange={(v) => set({ finish_points: { ...rules.finish_points, [type]: v } })}
          />
        ))}
        <ListField label="Sprint points" value={rules.sprint_points} onChange={(v) => set({ sprint_points: v })} />
        {Object.entries(rules.climb_points).map(([cat, list]) => (
          <ListField
            key={cat}
            label={`Climb points, category ${cat}`}
            value={list}
            onChange={(v) => set({ climb_points: { ...rules.climb_points, [cat]: v } })}
          />
        ))}
      </details>
      <div className="toolbar">
        <button type="button" className="primary" disabled={locked || problems} onClick={submit}>
          Save the rules
        </button>
      </div>
      {problems && <p className="error">Every number must be zero or more.</p>}
      {saved && (
        <p className="ok-box" role="status">
          Saved.
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </fieldset>
  );
}
