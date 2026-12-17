import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 960 },
  baseURL: "http://127.0.0.1:5173",
});
test("monitoring timeline and typed graph", async ({ page: p }) => {
  test.setTimeout(65000);
  const button = (name) => p.getByRole("button", { name, exact: true });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const shot = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../docs/screenshots/monitor-" + name + ".png",
      fullPage: !(await p.locator("dialog").count()),
    });
  };
  await p.goto("/monitoring");
  await button("Run locally").click();
  await expect(p.getByText(/Completed ·/)).toBeVisible();
  await button("Controlled replay").click();
  await expect(
    p
      .getByLabel("Source", { exact: true })
      .getByRole("option", { name: "Controlled replay" }),
  ).toHaveCount(1);
  await p
    .getByLabel("Source", { exact: true })
    .selectOption("Controlled replay");
  await shot("timeline");
  await p.getByLabel("Event type").selectOption("New asset");
  await button("New asset").click();
  await expect(p.locator("dialog")).toContainText("new.violet.example");
  await shot("event");
  if (await button("Acknowledge").count()) {
    await button("Acknowledge").click();
    await expect(p.getByText("Changes saved")).toBeVisible();
    await p
      .getByLabel("Source", { exact: true })
      .selectOption("Controlled replay");
    await p.getByLabel("Event type").selectOption("New asset");
    await button("New asset").click();
    await button("Reopen").click();
    await expect(p.locator("dialog")).toHaveCount(0);
  } else await button("Close").click();
  await button("Runs").click();
  await expect(p.locator("tbody")).toContainText("Manual");
  await shot("runs");
  await p.setViewportSize({ width: 390, height: 844 });
  await shot("mobile");
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await p.setViewportSize({ width: 1440, height: 960 });
  await p.goto("/graph");
  await p.getByLabel("Dependency path").selectOption("0");
  await button("Fit").click();
  await shot("graph");
  await button("Exit path").click();
  await p.getByLabel("Search nodes").fill("www.violet.example");
  await button("www.violet.example").click();
  await p.getByLabel("Relationship", { exact: true }).selectOption("Website");
  await p.locator(".chainGrid summary").first().click();
  await expect(p.locator(".chainGrid pre").first()).toBeVisible();
  await shot("neighbourhood");
  await p.setViewportSize({ width: 390, height: 844 });
  await button("Fit").click();
  await shot("graph-mobile");
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await p.getByText("Open asset record").click();
  await expect(p.locator("dialog")).toContainText("www.violet.example");
  expect(errors).toEqual([]);
});
