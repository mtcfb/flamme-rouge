import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { Standing } from "../api/types";
import { StandingsTable } from "./StandingsTable";

const rows: Standing[] = [
  { rank: 1, bib: 1, name: "Emre Kaçar", team: "Kaçkar Mountain Club", value: 15_127_310, gap: 0 },
  { rank: 2, bib: 11, name: "Théo Lefèvre", team: "Aegean Velo", value: 15_127_310, gap: 0 },
  { rank: 3, bib: 21, name: "Burak Şahin", team: "Bosphorus Pro Cycling", value: 15_129_310, gap: 2_000 },
];

afterEach(cleanup);

describe("StandingsTable", () => {
  it("shows the leader's time, s.t. for the same time and gaps after", () => {
    render(<StandingsTable rows={rows} timed official />);
    expect(screen.getByText("4:12:07")).toBeTruthy();
    expect(screen.getByText("s.t.")).toBeTruthy();
    expect(screen.getByText("+0:02")).toBeTruthy();
    expect(screen.getByText("Théo Lefèvre")).toBeTruthy();
    expect(screen.queryByText("Provisional")).toBeNull();
  });

  it("says Provisional when the result is not official", () => {
    render(<StandingsTable rows={rows} timed official={false} />);
    expect(screen.getByText("Provisional")).toBeTruthy();
  });

  it("shows points for a points classification", () => {
    render(<StandingsTable rows={[{ ...rows[0], value: 62 }]} timed={false} official />);
    expect(screen.getByText("62")).toBeTruthy();
    expect(screen.getByText("Points")).toBeTruthy();
  });
});
