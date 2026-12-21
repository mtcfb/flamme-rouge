import { describe, expect, it } from "vitest";

import { formatClock, formatGap, formatTime } from "./time";

describe("times", () => {
  it("formats a race time with hours", () => {
    expect(formatTime(15_127_310)).toBe("4:12:07");
    expect(formatTime(1_845_000)).toBe("0:30:45");
    expect(formatTime(null)).toBe("–");
  });

  it("formats gaps, with s.t. for the same time", () => {
    expect(formatGap(0)).toBe("s.t.");
    expect(formatGap(400)).toBe("s.t.");
    expect(formatGap(2_000)).toBe("+0:02");
    expect(formatGap(62_000)).toBe("+1:02");
    expect(formatGap(3_723_000)).toBe("+1:02:03");
  });

  it("keeps milliseconds for the desk", () => {
    expect(formatClock(15_127_310)).toBe("4:12:07.310");
    expect(formatClock(15_127_000)).toBe("4:12:07");
  });
});
