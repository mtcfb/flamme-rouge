import { useState, type FormEvent } from "react";

import { errorText } from "../../api/client";
import type { EventBody } from "./types";

/** Penalties, relegations, fines and disqualifications: each one needs a reason. */
export function JuryActions({ onSend }: { onSend: (events: EventBody[], reason: string) => Promise<void> }) {
  const [kind, setKind] = useState("PENALTY");
  const [bib, setBib] = useState("");
  const [penalty, setPenalty] = useState("TIME");
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setDone(false);
    const body: EventBody = { kind, bibs: [Number(bib)] };
    if (kind === "PENALTY") {
      body.penalty = penalty;
      body.amount = Number(amount);
    }
    if (kind === "FINE") body.amount = Number(amount);
    try {
      await onSend([body], reason.trim());
      setBib("");
      setAmount("");
      setReason("");
      setDone(true);
    } catch (e) {
      setError(errorText(e));
    }
  }

  const needsAmount = kind === "PENALTY" || kind === "FINE";
  return (
    <section className="panel" aria-labelledby="jury-title">
      <h2 id="jury-title">Jury decision</h2>
      <form className="form" onSubmit={submit}>
        <div className="row">
          <label>
            Decision
            <select value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="PENALTY">Penalty</option>
              <option value="RELEGATION">Relegation</option>
              <option value="FINE">Fine</option>
              <option value="DISQUALIFICATION">Disqualification</option>
            </select>
          </label>
          <label>
            Bib
            <input value={bib} onChange={(e) => setBib(e.target.value)} inputMode="numeric" required />
          </label>
          {kind === "PENALTY" && (
            <label>
              Of
              <select value={penalty} onChange={(e) => setPenalty(e.target.value)}>
                <option value="TIME">Seconds</option>
                <option value="POINTS">Points (points jersey)</option>
                <option value="MOUNTAINS">Mountain points</option>
              </select>
            </label>
          )}
          {needsAmount && (
            <label>
              {kind === "FINE" ? "Amount" : "How many"}
              <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="numeric" required />
            </label>
          )}
        </div>
        <label>
          Reason (required, published in the bulletin)
          <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <button type="submit" className="primary" disabled={!reason.trim() || !bib}>
          Record the decision
        </button>
        {done && <p className="ok-box" role="status">Recorded.</p>}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </form>
    </section>
  );
}
