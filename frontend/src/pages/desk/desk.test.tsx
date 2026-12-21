import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChecksPanel } from "./ChecksPanel";
import { PublishPanel } from "./PublishPanel";
import type { DeskCheck, PublishPreview } from "./types";

afterEach(cleanup);

const timeLimit: DeskCheck = {
  key: "TL:5:17",
  kind: "TIME_LIMIT",
  entry_ids: [17],
  bibs: [44],
  facts: { time_ms: 20_000_000, limit_ms: 19_000_000 },
  open: true,
  suggestion: null,
};

describe("ChecksPanel", () => {
  it("keeps the answers disabled until a reason is typed", () => {
    const answer = vi.fn().mockResolvedValue(undefined);
    render(<ChecksPanel checks={[timeLimit]} canDecide onAnswer={answer} />);
    const confirm = screen.getByRole("button", { name: "Out of the race" }) as HTMLButtonElement;
    expect(confirm.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Reason/), { target: { value: "Over the limit, no incident." } });
    expect(confirm.disabled).toBe(false);
    fireEvent.click(confirm);
    expect(answer).toHaveBeenCalledWith(
      expect.objectContaining({ kind: "TIME_LIMIT_DECISION", check_key: "TL:5:17", answer: "CONFIRM", bibs: [44] }),
      "Over the limit, no incident.",
    );
  });

  it("asks for the group's bib before giving a group time", () => {
    const finalKm: DeskCheck = { ...timeLimit, key: "FK:5:90", kind: "FINAL_KM", facts: { km: 141.2 } };
    render(<ChecksPanel checks={[finalKm]} canDecide onAnswer={vi.fn()} />);
    fireEvent.change(screen.getByLabelText(/Reason/), { target: { value: "Crash in the last 3 km." } });
    const group = screen.getByRole("button", { name: "Give the group's time" }) as HTMLButtonElement;
    expect(group.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Group time of bib/), { target: { value: "12" } });
    expect(group.disabled).toBe(false);
  });

  it("shows checks without answers to a timekeeper", () => {
    render(<ChecksPanel checks={[timeLimit]} canDecide={false} onAnswer={vi.fn()} />);
    expect(screen.getByText("The jury decides this.")).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("PublishPanel", () => {
  const preview: PublishPreview = {
    stage_id: 4,
    status: "UNDER_REVIEW",
    version: 3,
    open_checks: [],
    decisions: [],
    out: [],
    changes: [
      {
        correction_id: "c1",
        reason: "Wrong time for #12.",
        role: "JURY",
        stage_number: 4,
        at: "2026-12-21T15:00:00Z",
        voided: [],
        added: [],
      },
    ],
    later_stages: [
      { stage_id: 5, number: 5, effect: "REISSUE" },
      { stage_id: 6, number: 6, effect: "RECALCULATE" },
    ],
  };

  it("lists the later stages and what publishing does to them", () => {
    render(
      <MemoryRouter>
        <PublishPanel preview={preview} canPublish onPublish={vi.fn()} />
      </MemoryRouter>,
    );
    expect(screen.getByText("Stage 5")).toBeTruthy();
    expect(screen.getByText(/needs a new bulletin/)).toBeTruthy();
    expect(screen.getByText(/recalculated/)).toBeTruthy();
    expect(screen.getByText("Wrong time for #12.")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Publish bulletin" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("will not publish while a check is open", () => {
    render(
      <MemoryRouter>
        <PublishPanel preview={{ ...preview, open_checks: [timeLimit] }} canPublish onPublish={vi.fn()} />
      </MemoryRouter>,
    );
    expect((screen.getByRole("button", { name: "Publish bulletin" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
