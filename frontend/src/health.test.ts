import { describe, expect, it } from "vitest";

import { healthLabel } from "./health";

describe("healthLabel", () => {
  it("says both are up", () => {
    expect(healthLabel({ api: "ok", database: "ok" })).toBe("API ok · database ok");
  });

  it("says when the database is down", () => {
    expect(healthLabel({ api: "ok", database: "unavailable" })).toBe(
      "API ok · database unavailable",
    );
  });

  it("says when the API cannot be reached", () => {
    expect(healthLabel(null)).toBe("API unreachable");
  });
});
