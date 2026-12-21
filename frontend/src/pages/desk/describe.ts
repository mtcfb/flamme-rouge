import { formatClock, formatGap } from "../../lib/time";
import type { DeskCheck, DeskEvent } from "./types";

export function bibList(bibs: number[]): string {
  return bibs.map((b) => `#${b}`).join(", ");
}

/** One line for an event in the log. */
export function describeEvent(e: DeskEvent, checkpointName: (id: number) => string): string {
  const p = e.payload as Record<string, never>;
  const who = bibList(e.bibs);
  switch (e.kind) {
    case "FINISH":
      return `Finish ${who}${p.place ? `, place ${p.place}` : ""}, ${formatClock(p.time_ms)}`;
    case "PASSAGE":
      return `${checkpointName(p.checkpoint_id)}: ${who}, place ${p.place}${p.time_ms ? `, ${formatClock(p.time_ms)}` : ""}`;
    case "ABANDON":
      return `${p.status} ${who}`;
    case "INCIDENT":
      return `${String(p.incident).toLowerCase()} at km ${p.km}: ${who}`;
    case "TIME_LIMIT_DECISION":
      return `Time limit ${who}: ${p.answer === "CONFIRM" ? "confirmed out" : "reinstated"}`;
    case "FINAL_KM_DECISION":
      return `Final km ${who}: ${p.answer === "GROUP_TIME" ? "group time" : "dismissed"}`;
    case "PENALTY":
      return `Penalty ${who}: ${p.amount} ${p.penalty === "TIME" ? "s" : `${String(p.penalty).toLowerCase()} pts`}`;
    case "RELEGATION":
      return `Relegation ${who}`;
    case "FINE":
      return `Fine ${who}: ${p.amount}`;
    case "DISQUALIFICATION":
      return `Disqualification ${who}`;
    case "VOID":
      return `Correction: voids ${(p.voids as unknown as number[]).map((s) => `#${s}`).join(", ")}`;
    default:
      return `${e.kind} ${who}`;
  }
}

/** What the check is about, in words, from its facts. */
export function describeCheck(c: DeskCheck): string {
  const f = c.facts as Record<string, never>;
  switch (c.kind) {
    case "TIME_LIMIT":
      return `${bibList(c.bibs)} finished in ${formatClock(f.time_ms)}, over the limit of ${formatClock(f.limit_ms)} (${formatGap(f.time_ms - f.limit_ms)}).`;
    case "FINAL_KM":
      return `Incident at km ${f.km} involving ${bibList(c.bibs)}, inside the protected final kilometres.`;
    case "UNACCOUNTED":
      return `${bibList(c.bibs)} has no finish and no abandon.`;
    case "DECISION_STALE":
      return `The facts behind decision #${f.decision_seq} (${f.check_key}) changed since it was made. Answer it again.`;
  }
}

export const CHECK_TITLES: Record<DeskCheck["kind"], string> = {
  TIME_LIMIT: "Time limit",
  FINAL_KM: "Final kilometres",
  UNACCOUNTED: "Rider not accounted for",
  DECISION_STALE: "Decision to review",
};
