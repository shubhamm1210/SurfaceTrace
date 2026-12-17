import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 940 },
  baseURL: "http://127.0.0.1:5173",
});
test("public history, controlled replay and reviewed evidence", async ({
  page: p,
}) => {
  test.setTimeout(90000);
  const button = (name) => p.getByRole("button", { name, exact: true });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const shot = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../docs/screenshots/threat-" + name + ".png",
      fullPage: !(await p.locator("dialog").count()),
    });
  };
  await p.goto("/threats");
  await expect(button("Sync providers")).toBeVisible();
  if (await button("Load cache").count()) await button("Load cache").click();
  await expect(p.locator("tbody tr")).toHaveCount(10);
  await shot("inventory");
  await p.getByLabel("Search records").fill("35195");
  await button("CVE-2024-35195").click();
  await expect(p.locator("dialog")).toContainText("EPSS observations");
  await button("Close").click();
  await button("Controlled replay").click();
  await expect(
    p.getByText(/Controlled replay · Synthetic values/),
  ).toBeVisible();
  await expect(p.locator("tbody tr")).toHaveCount(7);
  await button("Changes").click();
  await expect(p.locator("tbody tr")).toHaveCount(8);
  await shot("changes");
  await button("Alerts").click();
  await p
    .getByLabel("Change", { exact: true })
    .selectOption("Affected versions");
  await button("CVE-2019-10906").click();
  await expect(p.locator("dialog")).toContainText("Affected → Unaffected");
  await shot("alert");
  if (await button("Acknowledge").count()) {
    await button("Acknowledge").click();
    await expect(p.getByText("Review saved")).toBeVisible();
    await button("CVE-2019-10906").click();
    await expect(p.locator("dialog")).toContainText("Acknowledged");
    await button("Reopen").click();
    await expect(p.locator("dialog")).toHaveCount(0);
  } else await button("Close").click();
  await p.setViewportSize({ width: 390, height: 844 });
  await button("CVE-2019-10906").click();
  await shot("mobile-detail");
  expect(
    await p
      .locator("dialog")
      .evaluate((el) => el.scrollWidth <= el.clientWidth),
  ).toBeTruthy();
  await button("Close").click();
  await button("Public history").click();
  await expect(p.locator("tbody tr")).toHaveCount(10);
  await shot("mobile");
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  expect(errors).toEqual([]);
});
