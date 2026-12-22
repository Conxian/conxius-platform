import { afterEach, describe, expect, it } from "vitest";
import {
  DEFAULT_CART_MANDATES,
  DEFAULT_FRONTENDS,
  DEFAULT_OPERATORS,
  DEFAULT_SIDL_PROPOSALS,
  demoCartMandates,
} from "@/lib/sidl/defaults";

describe("SIDL seed defaults", () => {
  afterEach(() => {
    delete process.env.CONXIAN_SIDL_DEMO_CART;
  });

  it("seeds no governance identity, because recognising one asserts policy authority", () => {
    expect(Object.keys(DEFAULT_OPERATORS)).toHaveLength(0);
    expect(Object.keys(DEFAULT_FRONTENDS)).toHaveLength(0);
  });

  it("seeds no proposal and no cart mandate", () => {
    expect(Object.keys(DEFAULT_SIDL_PROPOSALS)).toHaveLength(0);
    expect(Object.keys(DEFAULT_CART_MANDATES)).toHaveLength(0);
  });

  it("leaves the demo cart off unless the flag is set", () => {
    expect(demoCartMandates()).toEqual({});
  });

  it("computes the demo cart timestamp instead of typing a date", () => {
    process.env.CONXIAN_SIDL_DEMO_CART = "1";
    const now = new Date("2026-12-22T05:00:00.000Z");

    const mandates = demoCartMandates(now);

    expect(Object.keys(mandates)).toEqual(["sbtc-yield-frame"]);
    expect(mandates["sbtc-yield-frame"].createdAtIso).toBe(now.toISOString());
    expect(mandates["sbtc-yield-frame"].createdAtIso).not.toBe("2026-04-01T00:00:00.000Z");
    expect(mandates["sbtc-yield-frame"].title).toContain("demo fixture");
  });
});
