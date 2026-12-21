import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RulesForm } from "./RulesForm";

afterEach(cleanup);

const settings = {
  finish_bonuses_s: [10, 6, 4],
  sprint_bonuses_s: [3, 2, 1],
  finish_points: { FLAT: [50, 30] },
  sprint_points: [20, 17],
  climb_points: { HC: [20, 15] },
  time_limit_pct: { FLAT: 8, ITT: 30 },
  youth_born_on_or_after: "2002-01-01",
  use_points: true,
  use_mountains: true,
  use_youth: true,
};

describe("RulesForm", () => {
  it("sends the changed youth date and bonuses", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    render(<RulesForm settings={settings} locked={false} oneDay={false} save={save} />);
    fireEvent.change(screen.getByLabelText("Youth: born on or after"), { target: { value: "2003-01-01" } });
    fireEvent.change(screen.getByLabelText("Finish bonus seconds"), { target: { value: "12, 8, 5" } });
    fireEvent.click(screen.getByRole("button", { name: "Save the rules" }));
    await waitFor(() =>
      expect(save).toHaveBeenCalledWith(
        expect.objectContaining({ youth_born_on_or_after: "2003-01-01", finish_bonuses_s: [12, 8, 5] }),
      ),
    );
  });

  it("will not save a number that is not a number", () => {
    render(<RulesForm settings={settings} locked={false} oneDay={false} save={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Sprint bonus seconds"), { target: { value: "3, x" } });
    expect((screen.getByRole("button", { name: "Save the rules" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("is locked once the race has started", () => {
    render(<RulesForm settings={settings} locked oneDay={false} save={vi.fn()} />);
    expect((screen.getByRole("button", { name: "Save the rules" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
