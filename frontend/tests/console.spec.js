import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 900 },
  baseURL: "http://127.0.0.1:5173",
});
test("seeded console workflow", async ({ page: p }) => {
  const capture = async (name) =>
    p.screenshot({
      path: "../docs/screenshots/" + name + ".png",
      fullPage: true,
    });
  const button = (name) => p.getByRole("button", { name, exact: true });
  const nav = (name) => p.getByRole("link", { name, exact: true });
  await p.goto("/");
  await expect(p.locator("tbody tr")).toHaveCount(5);
  await p.evaluate(() => document.fonts.ready);
  await capture("overview");
  await nav("Asset Inventory").click();
  await expect(p.locator("tbody tr")).toHaveCount(7);
  await capture("assets");
  await p.getByLabel("Environment", { exact: true }).selectOption("Production");
  await expect(button("www.violet.example")).toBeVisible();
  await p.getByLabel("Ownership", { exact: true }).selectOption("Third-party");
  await expect(p.getByText("No records match your filters.")).toBeVisible();
  await capture("empty");
  await button("Clear").click();
  await p.getByLabel("Tracking", { exact: true }).selectOption("Untracked");
  await expect(button("legacy.violet.example")).toBeVisible();
  await button("Clear").click();
  await button("Hostname").click();
  await expect(p.locator("th").first()).toHaveAttribute(
    "aria-sort",
    /ascending|descending/,
  );
  await p.getByLabel("Rows per page").selectOption("5");
  await button("Next page").click();
  await expect(p.locator("tbody tr")).toHaveCount(2);
  await button("Previous page").click();
  await p.getByLabel("Search records").fill("payments");
  await button("payments.vendor.example").click();
  await expect(p.locator("pre")).toContainText("third-party");
  await capture("asset-detail");
  await p.keyboard.press("Escape");
  await button("Refresh").click();
  await expect(p.locator("tbody tr")).toHaveCount(7);
  await button("Toggle sidebar").click();
  await nav("Evidence Explorer").click();
  await expect(p.locator("tbody tr")).toHaveCount(7);
  await button("Toggle sidebar").click();
  await capture("evidence");
  await button("www.violet.example").click();
  await expect(p.locator("pre")).toContainText("www.violet.example");
  await capture("evidence-detail");
  await button("Close").click();
  await nav("Vulnerabilities").click();
  await expect(p.getByText("Not implemented in Phase 0.")).toBeVisible();
  await p.setViewportSize({ width: 390, height: 844 });
  for (const path of ["/", "/assets", "/evidence"]) {
    await p.goto(path);
    await expect(p.locator("tbody tr").first()).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
    await capture(path === "/" ? "mobile" : path.slice(1) + "-mobile");
  }
  await button("Open menu").click();
  await nav("Overview").click();
  await expect(p.locator("h1")).toHaveText("Overview");
});
test("loading and failure recovery", async ({ page: p }) => {
  let release;
  const gate = new Promise((resolve) => (release = resolve));
  await p.route(
    "**:8000/assets",
    async (route) => {
      await gate;
      await route.abort();
    },
    { times: 1 },
  );
  await p.goto("/assets");
  await expect(p.getByText("Loading records…")).toBeVisible();
  release();
  await expect(p.getByText("Unable to load records.")).toBeVisible();
  await p.getByText("Retry").click();
  await expect(p.locator("tbody tr")).toHaveCount(7);
});
