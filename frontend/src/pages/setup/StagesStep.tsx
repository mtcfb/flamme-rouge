import { useState } from "react";

import { errorText } from "../../api/client";
import type { StageType } from "../../api/types";
import type { CheckpointSpec, SetupPage, StageSpec } from "./types";

const TYPES: StageType[] = ["FLAT", "HILLY", "MOUNTAIN", "ITT"];

function blankStage(number: number, after?: StageSpec): StageSpec {
  const date = after ? new Date(new Date(after.date).getTime() + 86_400_000).toISOString().slice(0, 10) : "";
  return {
    number,
    date,
    start_place: after?.finish_place ?? "",
    finish_place: "",
    stage_type: "FLAT",
    distance_km: 150,
    summit_finish: false,
    protected_km: 3,
    protected_approval_ref: null,
    checkpoints: [],
  };
}

function StageEditor({
  stage,
  onChange,
  onRemove,
}: {
  stage: StageSpec;
  onChange: (s: StageSpec) => void;
  onRemove?: () => void;
}) {
  const set = (change: Partial<StageSpec>) => onChange({ ...stage, ...change });
  const setCp = (i: number, change: Partial<CheckpointSpec>) =>
    set({ checkpoints: stage.checkpoints.map((c, j) => (i === j ? { ...c, ...change } : c)) });
  const needsRef = stage.protected_km > 3;

  return (
    <fieldset className="panel">
      <legend>
        <strong>Stage {stage.number}</strong>
      </legend>
      <div className="row">
        <label className="field">
          Date
          <input type="date" value={stage.date} onChange={(e) => set({ date: e.target.value })} required />
        </label>
        <label className="field">
          Start
          <input value={stage.start_place} onChange={(e) => set({ start_place: e.target.value })} />
        </label>
        <label className="field">
          Finish
          <input value={stage.finish_place} onChange={(e) => set({ finish_place: e.target.value })} />
        </label>
      </div>
      <div className="row">
        <label className="field">
          Type
          <select value={stage.stage_type} onChange={(e) => set({ stage_type: e.target.value as StageType })}>
            {TYPES.map((t) => (
              <option key={t} value={t}>
                {t === "ITT" ? "Individual time trial" : t[0] + t.slice(1).toLowerCase()}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Distance (km)
          <input
            inputMode="decimal"
            value={stage.distance_km}
            onChange={(e) => set({ distance_km: Number(e.target.value) })}
          />
        </label>
        <label className="field">
          Protected final km (3–5)
          <input
            inputMode="decimal"
            value={stage.protected_km}
            onChange={(e) => set({ protected_km: Number(e.target.value) })}
          />
        </label>
        <label className="field" style={{ flex: "0 0 auto" }}>
          Summit finish
          <input
            type="checkbox"
            checked={stage.summit_finish}
            onChange={(e) => set({ summit_finish: e.target.checked })}
          />
        </label>
      </div>
      {needsRef && (
        <label className="field">
          Approval reference (needed for a zone above 3 km)
          <input
            value={stage.protected_approval_ref ?? ""}
            onChange={(e) => set({ protected_approval_ref: e.target.value || null })}
          />
        </label>
      )}
      <h3>Sprints and climbs</h3>
      {stage.checkpoints.length === 0 && <p className="muted small">None.</p>}
      {stage.checkpoints.map((c, i) => (
        <div className="row" key={i}>
          <label className="field">
            Kind
            <select
              value={c.kind}
              onChange={(e) =>
                setCp(i, {
                  kind: e.target.value as CheckpointSpec["kind"],
                  category: e.target.value === "CLIMB" ? "2" : null,
                })
              }
            >
              <option value="SPRINT">Sprint</option>
              <option value="CLIMB">Climb</option>
            </select>
          </label>
          <label className="field">
            Name
            <input value={c.name} onChange={(e) => setCp(i, { name: e.target.value })} />
          </label>
          <label className="field">
            At km
            <input inputMode="decimal" value={c.km} onChange={(e) => setCp(i, { km: Number(e.target.value) })} />
          </label>
          {c.kind === "CLIMB" && (
            <label className="field">
              Category
              <select value={c.category ?? "2"} onChange={(e) => setCp(i, { category: e.target.value })}>
                {["HC", "1", "2", "3", "4"].map((cat) => (
                  <option key={cat}>{cat}</option>
                ))}
              </select>
            </label>
          )}
          {c.kind === "SPRINT" && (
            <label className="field" style={{ flex: "0 0 auto" }}>
              Bonus seconds
              <input type="checkbox" checked={c.bonus} onChange={(e) => setCp(i, { bonus: e.target.checked })} />
            </label>
          )}
          <button
            type="button"
            className="linklike"
            onClick={() => set({ checkpoints: stage.checkpoints.filter((_, j) => j !== i) })}
          >
            Remove
          </button>
        </div>
      ))}
      <div className="toolbar">
        <button
          type="button"
          className="secondary"
          onClick={() =>
            set({
              checkpoints: [
                ...stage.checkpoints,
                { kind: "SPRINT", name: "", km: Math.round(stage.distance_km / 2), category: null, bonus: true },
              ],
            })
          }
        >
          Add a sprint or climb
        </button>
        {onRemove && (
          <button type="button" className="linklike" onClick={onRemove}>
            Remove stage {stage.number}
          </button>
        )}
      </div>
    </fieldset>
  );
}

/** Every stage of the edition, edited together and saved in one go. */
export function StagesStep({
  page,
  locked,
  save,
}: {
  page: SetupPage;
  locked: boolean;
  save: (stages: StageSpec[]) => Promise<void>;
}) {
  const oneDay = page.race.kind === "ONE_DAY";
  const [stages, setStages] = useState<StageSpec[]>(() =>
    page.stages.length > 0
      ? page.stages.map(({ number, date, start_place, finish_place, stage_type, distance_km, summit_finish, protected_km, protected_approval_ref, checkpoints }) => ({
          number,
          date,
          start_place,
          finish_place,
          stage_type,
          distance_km,
          summit_finish,
          protected_km,
          protected_approval_ref,
          checkpoints: checkpoints.map(({ kind, name, km, category, bonus }) => ({ kind, name, km, category, bonus })),
        }))
      : [blankStage(1)],
  );
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function submit() {
    setError(null);
    setSaved(false);
    try {
      await save(stages.map((s, i) => ({ ...s, number: i + 1 })));
      setSaved(true);
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section>
      <h2>{oneDay ? "The race day" : "Stages"}</h2>
      {locked && <p className="notice">The race has started: stages are locked.</p>}
      {!locked && page.status === "READY" && (
        <p className="notice">Saving changes takes the race off the public calendar until you mark it ready again.</p>
      )}
      <fieldset disabled={locked} style={{ border: 0, padding: 0, margin: 0 }}>
        {stages.map((s, i) => (
          <StageEditor
            key={i}
            stage={{ ...s, number: i + 1 }}
            onChange={(next) => setStages((all) => all.map((x, j) => (i === j ? next : x)))}
            onRemove={stages.length > 1 ? () => setStages((all) => all.filter((_, j) => j !== i)) : undefined}
          />
        ))}
        <div className="toolbar">
          {!oneDay && (
            <button
              type="button"
              className="secondary"
              onClick={() => setStages((all) => [...all, blankStage(all.length + 1, all[all.length - 1])])}
            >
              Add a stage
            </button>
          )}
          <button type="button" className="primary" onClick={submit}>
            Save {oneDay ? "the race day" : "the stages"}
          </button>
        </div>
      </fieldset>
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
    </section>
  );
}
