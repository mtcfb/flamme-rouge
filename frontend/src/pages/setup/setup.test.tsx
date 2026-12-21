import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { StartListStep } from "./StartListStep";
import type { SetupPage, StartListPreview } from "./types";

afterEach(cleanup);

const page: SetupPage = {
  id: 9,
  year: 2027,
  status: "DRAFT",
  next_step: "start_list",
  race: { id: 3, name: "Cappadocia Grand Prix", country: "TUR", kind: "STAGE_RACE" },
  settings: {},
  missing_for_ready: ["a start list"],
  stages: [],
  entries: [],
};

const good = { row: 1, bib: 1, name: "Emre Kaçar", nationality: "TUR", birth_date: "1999-04-12", team: "Kaçkar", error: null };

function save() {
  return screen.getByRole("button", { name: "Save the start list" }) as HTMLButtonElement;
}

async function checkWith(preview: StartListPreview) {
  const saveFn = vi.fn().mockResolvedValue(undefined);
  render(<StartListStep page={page} locked={false} check={vi.fn().mockResolvedValue(preview)} save={saveFn} />);
  fireEvent.change(screen.getByLabelText("Riders"), { target: { value: "some lines" } });
  expect(save().disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "Check the list" }));
  await waitFor(() => screen.getByText(/lines? need fixing|every line is right/));
  return saveFn;
}

describe("StartListStep", () => {
  it("keeps Save disabled while a line is wrong", async () => {
    await checkWith({
      rows: [good, { ...good, row: 2, bib: 1, error: "bib 1 is used twice" }],
      valid: false,
    });
    expect(screen.getByText("bib 1 is used twice")).toBeTruthy();
    expect(screen.getByText("1 of 2 lines need fixing; nothing can be saved yet.")).toBeTruthy();
    expect(save().disabled).toBe(true);
  });

  it("saves once every line is right, and asks for a new check after an edit", async () => {
    const saveFn = await checkWith({ rows: [good], valid: true });
    expect(save().disabled).toBe(false);
    fireEvent.change(screen.getByLabelText("Riders"), { target: { value: "edited" } });
    expect(save().disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Riders"), { target: { value: "some lines" } });
    fireEvent.click(save());
    await waitFor(() => expect(saveFn).toHaveBeenCalledWith("some lines"));
  });
});
