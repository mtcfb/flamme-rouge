import { useState } from "react";

import { CHECK_TITLES, describeCheck } from "./describe";
import type { DeskCheck, EventBody } from "./types";

type Answer = { answer: string; label: string };

const ANSWERS: Record<string, Answer[]> = {
  TL: [
    { answer: "CONFIRM", label: "Out of the race" },
    { answer: "REINSTATE", label: "Reinstate" },
  ],
  FK: [
    { answer: "GROUP_TIME", label: "Give the group's time" },
    { answer: "DISMISS", label: "No protection" },
  ],
};

/** The check a decision answers, its facts and its kind (TL or FK). */
function target(check: DeskCheck): { key: string; facts: Record<string, unknown>; prefix: string } {
  if (check.kind === "DECISION_STALE") {
    const key = String(check.facts.check_key);
    return { key, facts: (check.facts.now ?? {}) as Record<string, unknown>, prefix: key.split(":")[0] };
  }
  return { key: check.key, facts: check.facts, prefix: check.kind === "TIME_LIMIT" ? "TL" : "FK" };
}

export function CheckCard({
  check,
  onAnswer,
}: {
  check: DeskCheck;
  onAnswer: (event: EventBody, reason: string) => Promise<void>;
}) {
  const [reason, setReason] = useState("");
  const [groupOf, setGroupOf] = useState("");
  const [busy, setBusy] = useState(false);
  const { key, facts, prefix } = target(check);
  const answers = check.kind === "UNACCOUNTED" ? [] : ANSWERS[prefix] ?? [];
  const id = `reason-${check.key}`;

  async function send(answer: string) {
    const event: EventBody = {
      kind: prefix === "TL" ? "TIME_LIMIT_DECISION" : "FINAL_KM_DECISION",
      bibs: check.bibs,
      check_key: key,
      answer,
      facts,
    };
    if (answer === "GROUP_TIME") event.group_of_bib = Number(groupOf);
    setBusy(true);
    try {
      await onAnswer(event, reason.trim());
      setReason("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={check.kind === "DECISION_STALE" ? "check stale" : "check"}>
      <strong>{CHECK_TITLES[check.kind]}</strong>
      <p className="facts">{describeCheck(check)}</p>
      {check.suggestion && <p className="facts">Hint: {check.suggestion}</p>}
      {answers.length === 0 ? (
        <p className="facts">Record a finish or an abandon for this rider.</p>
      ) : (
        <>
          <label className="field" htmlFor={id}>
            Reason (required, published in the bulletin)
            <textarea id={id} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          {prefix === "FK" && (
            <label className="field">
              Group time of bib (for "Give the group's time")
              <input inputMode="numeric" value={groupOf} onChange={(e) => setGroupOf(e.target.value)} />
            </label>
          )}
          <div className="toolbar">
            {answers.map((a) => (
              <button
                key={a.answer}
                type="button"
                className="secondary"
                disabled={busy || !reason.trim() || (a.answer === "GROUP_TIME" && !/^\d+$/.test(groupOf))}
                onClick={() => send(a.answer)}
              >
                {a.label}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

export function ChecksPanel({
  checks,
  canDecide,
  onAnswer,
}: {
  checks: DeskCheck[];
  canDecide: boolean;
  onAnswer: (event: EventBody, reason: string) => Promise<void>;
}) {
  const open = checks.filter((c) => c.open);
  return (
    <section className="panel" aria-labelledby="checks-title">
      <h2 id="checks-title">Needs a decision ({open.length})</h2>
      {open.length === 0 && <p className="muted">Nothing open.</p>}
      {open.map((check) =>
        canDecide ? (
          <CheckCard key={check.key} check={check} onAnswer={onAnswer} />
        ) : (
          <div key={check.key} className="check">
            <strong>{CHECK_TITLES[check.kind]}</strong>
            <p className="facts">{describeCheck(check)}</p>
            <p className="facts">The jury decides this.</p>
          </div>
        ),
      )}
    </section>
  );
}
