import { describe, expect, it } from "vitest";
import { displayKampala, kampalaInputToUtc, utcToKampalaInput } from "@/lib/demo/core";

describe("demo time conversion", () => {
  it("treats a datetime-local value as Africa/Kampala (UTC+3)", () => {
    expect(kampalaInputToUtc("2026-12-06T09:00")).toBe("2026-12-06T06:00:00.000Z");
    expect(kampalaInputToUtc("not-a-time")).toBeNull();
  });

  it("round-trips a UTC instant into the Kampala form value", () => {
    expect(utcToKampalaInput("2026-12-06T06:00:00.000Z")).toBe("2026-12-06T09:00");
  });

  it("shows Kampala time with a label, never the device timezone", () => {
    expect(displayKampala("2026-12-06T06:00:00.000Z")).toContain("09:00");
    expect(displayKampala("2026-12-06T06:00:00.000Z")).toContain("Kampala");
  });
});
