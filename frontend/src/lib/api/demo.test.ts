import { beforeEach, describe, expect, it } from "vitest";

import { DEMO_EMAILS, DEMO_READ_ONLY_MESSAGE, demoRequest, shiftDates, weekShift } from "./demo";

describe("weekShift", () => {
  it("moves whole weeks so Mondays stay Mondays", () => {
    expect(weekShift("2026-12-10", new Date(2026, 11, 10))).toBe(0);
    expect(weekShift("2026-12-10", new Date(2026, 11, 16))).toBe(7);
    expect(weekShift("2026-12-10", new Date(2027, 2, 1))).toBe(84);
  });
});

describe("shiftDates", () => {
  it("shifts plain dates and datetimes", () => {
    expect(shiftDates('{"d":"2026-12-28","t":"2026-12-07T10:00:00Z"}', 7)).toBe(
      '{"d":"2027-01-04","t":"2026-12-14T10:00:00Z"}',
    );
  });

  it("shifts dates inside query strings back", () => {
    expect(shiftDates("/callup?week=2027-01-04", -7)).toBe("/callup?week=2026-12-28");
  });
});

describe("demoRequest", () => {
  beforeEach(() => sessionStorage.clear());

  it("asks to pick a persona before anything else", async () => {
    const result = await demoRequest("/auth/refresh", "POST", undefined);
    expect(result.status).toBe(401);
  });

  it("logs in as the persona of the email and keeps it on refresh", async () => {
    await demoRequest("/auth/login", "POST", { email: DEMO_EMAILS.player, password: "demo" });
    expect((await demoRequest("/auth/refresh", "POST", undefined)).status).toBe(200);
    const me = await demoRequest("/auth/me", "GET", undefined);
    expect((me.envelope.data as { role: string }).role).toBe("player");
    await demoRequest("/auth/logout", "POST", undefined);
    expect((await demoRequest("/auth/refresh", "POST", undefined)).status).toBe(401);
  });

  it("serves the coach the whole app", async () => {
    await demoRequest("/auth/login", "POST", { email: DEMO_EMAILS.coach, password: "demo" });
    const players = await demoRequest("/players", "GET", undefined);
    expect((players.envelope.data as unknown[]).length).toBeGreaterThan(10);
  });

  it("accepts every item of a live-match sync", async () => {
    await demoRequest("/auth/login", "POST", { email: DEMO_EMAILS.coach, password: "demo" });
    const result = await demoRequest("/matches/abc/sync", "POST", {
      events: [{ id: "e1" }],
      lineup_events: [{ id: "l1" }],
    });
    expect(result.envelope.data).toEqual({ accepted: ["e1", "l1"], duplicates: [], rejected: [] });
  });

  it("refuses other writes with a clear message", async () => {
    await demoRequest("/auth/login", "POST", { email: DEMO_EMAILS.coach, password: "demo" });
    const result = await demoRequest("/players", "POST", { name: "X" });
    expect(result.status).toBe(403);
    expect(result.envelope.error?.message).toBe(DEMO_READ_ONLY_MESSAGE);
  });
});
