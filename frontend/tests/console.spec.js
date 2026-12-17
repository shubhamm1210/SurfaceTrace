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
  const assetCount = (
    await (await p.request.get("http://127.0.0.1:8000/assets")).json()
  ).length;
  await expect(p.locator("tbody tr")).toHaveCount(Math.min(10, assetCount));
  await capture("assets");
  await p.getByLabel("Environment", { exact: true }).selectOption("Production");
  await expect(button("www.violet.example")).toBeVisible();
  await p.getByLabel("Ownership", { exact: true }).selectOption("Third-party");
  await expect(p.getByText("No records match your filters.")).toBeVisible();
  await capture("empty");
  await button("Clear").click();
  await p.getByLabel("Tracking", { exact: true }).selectOption("Untracked");
  await p.getByLabel("Search records").fill("legacy.violet");
  await expect(button("legacy.violet.example")).toBeVisible();
  await button("Clear").click();
  await button("Hostname").click();
  await expect(p.locator("th").first()).toHaveAttribute(
    "aria-sort",
    /ascending|descending/,
  );
  await p.getByLabel("Rows per page").selectOption("5");
  await button("Next page").click();
  await expect(p.locator("tbody tr")).toHaveCount(Math.min(5, assetCount - 5));
  await button("Previous page").click();
  await p.getByLabel("Search records").fill("payments");
  await button("payments.vendor.example").click();
  await expect(
    p.locator("pre").filter({ hasText: "Synthetic Vendor" }),
  ).toContainText("third-party");
  await capture("asset-detail");
  await p.keyboard.press("Escape");
  await button("Refresh").click();
  await expect(p.locator("tbody tr")).toHaveCount(Math.min(10, assetCount));
  await button("Toggle sidebar").click();
  await nav("Evidence Explorer").click();
  await expect(p.locator("tbody tr").first()).toBeVisible();
  await button("Toggle sidebar").click();
  await capture("evidence");
  await p.getByLabel("Search records").fill("www.violet.example");
  await button("www.violet.example").first().click();
  await expect(p.locator("pre")).toContainText("www.violet.example");
  await capture("evidence-detail");
  await button("Close").click();
  await nav("Third-Party Risks").click();
  await expect(p.getByText("Not implemented in Phase 3.")).toBeVisible();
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
  await expect(p.locator("tbody tr").first()).toBeVisible();
});

test("synthetic discovery, review and replay", async ({ page: p }) => {
  const capture = (name) =>
    p.screenshot({
      path: "../docs/screenshots/" + name + ".png",
      fullPage: true,
    });
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  await p.goto("/infrastructure");
  await click("Run discovery");
  await expect(p.getByRole("dialog")).toContainText("Partial");
  await expect(p.getByRole("dialog")).toContainText("Line 23");
  await click("Close");
  await expect(
    p
      .getByText("Possible shadow", { exact: true })
      .filter({ visible: true })
      .first(),
  ).toBeVisible();
  await capture("infrastructure");
  await p.getByLabel("Review", { exact: true }).selectOption("Possible shadow");
  await expect(p.locator("tbody tr")).toHaveCount(1);
  await click("archive.violet.example");
  await expect(p.getByRole("dialog")).toContainText("corroborated");
  await expect(p.locator("pre")).toHaveCount(4);
  await capture("attribution");
  await click("Close");
  await p.getByLabel("Review", { exact: true }).selectOption("Conflict");
  await click("mail.violet.example");
  await expect(p.getByRole("dialog")).toContainText(
    "Resolve conflicting claims",
  );
  await click("Close");
  await p
    .getByRole("link", { name: "Discovery History", exact: true })
    .first()
    .click();
  await expect(p.locator("tbody tr").first()).toBeVisible();
  await click("Run discovery");
  await expect(p.getByRole("dialog")).toContainText("New assets0");
  await capture("run-details");
  await click("Close");
  await capture("discovery-history");
  await p.setViewportSize({ width: 390, height: 844 });
  for (const path of ["discovery", "infrastructure"]) {
    await p.goto("/" + path);
    await expect(p.locator("tbody tr").first()).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
    await capture(path + "-mobile");
  }
});
