import { describe, expect, it } from "vitest";
import { formatINR, formatISTDate } from "../src/lib/formatters";

describe("Indian Formatters", () => {
  it("formats INR currency with Indian numbering commas", () => {
    expect(formatINR(125000)).toContain("1,25,000.00");
    expect(formatINR(125000)).toContain("₹");
  });

  it("formats IST dates cleanly", () => {
    expect(formatISTDate("2026-08-15")).toContain("2026");
    expect(formatISTDate(null)).toBe("—");
  });
});
