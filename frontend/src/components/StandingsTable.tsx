import type { ResultRow, Standing, TeamStanding } from "../api/types";
import { formatGap, formatTime } from "../lib/time";

const OUT: Record<string, string> = { DNF: "DNF", DNS: "DNS", OTL: "OTL", DSQ: "DSQ" };

function Rider({ name, team, bib }: { name: string | null; team: string | null; bib: number | null }) {
  return (
    <td className="rider">
      <span className="name">{name}</span>
      <span className="team">
        {team}
        {bib !== null && <span className="bib"> · #{bib}</span>}
      </span>
    </td>
  );
}

/** The stage result: place, rider, time, gap, bonus. Riders out are listed last with the reason. */
export function ResultTable({ rows, official }: { rows: ResultRow[]; official: boolean }) {
  return (
    <div className="table-wrap">
      {!official && <p className="provisional-tag">Provisional: the jury has not published this result yet.</p>}
      <table className="standings">
        <thead>
          <tr>
            <th className="num">#</th>
            <th>Rider</th>
            <th className="num">Time</th>
            <th className="num">Gap</th>
            <th className="num hide-sm">Bonus</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={`${r.bib}-${r.status}`} className={r.place === null ? "out" : undefined}>
              <td className="num">{r.place ?? OUT[r.status] ?? r.status}</td>
              <Rider name={r.name} team={r.team} bib={r.bib} />
              <td className="num">{r.place === 1 ? formatTime(r.time_ms) : ""}</td>
              <td className="num">{r.place && r.place > 1 ? formatGap(r.gap_ms) : ""}</td>
              <td className="num hide-sm">{r.bonus_s ? `${r.bonus_s}″` : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** A classification. ``timed``: values are times (GC, youth); otherwise points. */
export function StandingsTable({
  rows,
  timed,
  official,
}: {
  rows: Standing[];
  timed: boolean;
  official: boolean;
}) {
  if (rows.length === 0) return <p className="muted">No standings yet.</p>;
  return (
    <div className="table-wrap">
      {!official && <p className="provisional-tag">Provisional</p>}
      <table className="standings">
        <thead>
          <tr>
            <th className="num">#</th>
            <th>Rider</th>
            <th className="num">{timed ? "Time" : "Points"}</th>
            {timed && <th className="num">Gap</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.bib ?? s.rank}>
              <td className="num">{s.rank}</td>
              <Rider name={s.name} team={s.team} bib={s.bib} />
              <td className="num">{timed ? (s.rank === 1 ? formatTime(s.value) : "") : s.value}</td>
              {timed && <td className="num">{s.rank === 1 ? "" : formatGap(s.gap)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function TeamTable({ rows, official }: { rows: TeamStanding[]; official: boolean }) {
  if (rows.length === 0) return <p className="muted">No standings yet.</p>;
  return (
    <div className="table-wrap">
      {!official && <p className="provisional-tag">Provisional</p>}
      <table className="standings">
        <thead>
          <tr>
            <th className="num">#</th>
            <th>Team</th>
            <th className="num">Time</th>
            <th className="num">Gap</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.team ?? s.rank}>
              <td className="num">{s.rank}</td>
              <td>{s.team}</td>
              <td className="num">{s.rank === 1 ? formatTime(s.value) : ""}</td>
              <td className="num">{s.rank === 1 ? "" : formatGap(s.gap)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
