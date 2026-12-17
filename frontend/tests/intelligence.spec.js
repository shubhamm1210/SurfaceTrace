import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 900 },
  baseURL: "http://127.0.0.1:5173",
});
test("cached advisory and synthetic declaration review", async ({
  page: p,
}) => {
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  const capture = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../docs/screenshots/" + name + ".png",
      fullPage: !(await p.locator("dialog").count()),
    });
  };
  await p.goto("/vulnerabilities");
  await click("Run local review");
  await expect(p.getByText("Local review complete")).toBeVisible();
  await expect(p.locator("tbody tr")).toHaveCount(6);
  await p.reload();
  await expect(p.locator("tbody tr")).toHaveCount(6);
  await capture("vulnerabilities");
  await p.locator("details.sourceStatus:not(.localReview) > summary").click();
  await expect(p.getByText("CISA KEV", { exact: true })).toBeVisible();
  await p.locator("details.sourceStatus:not(.localReview) > summary").click();
  await p.getByLabel("Applicability", { exact: true }).selectOption("Affected");
  await expect(p.locator("tbody tr")).toHaveCount(1);
  await click("uat.violet.example");
  await expect(p.locator("dialog")).toContainText("Decision evidence");
  await expect(p.locator("dialog")).toContainText("Public advisory");
  await expect(p.locator("pre")).toHaveCount(2);
  await capture("applicability");
  await p
    .getByRole("heading", { name: "Public advisory" })
    .evaluate((el) => el.scrollIntoView());
  await capture("public-advisory");
  await click("Close");
  await click("Clear");
  await p.getByLabel("Technology", { exact: true }).selectOption("Requests");
  await p.getByLabel("Severity", { exact: true }).selectOption({ index: 1 });
  await click("excluded.violet.example");
  await expect(p.locator("dialog")).toContainText("Multiple versions");
  await p.keyboard.press("Escape");
  await p.goto("/infrastructure");
  await p.getByRole("link", { name: "Technologies", exact: true }).click();
  await expect(p.locator("tbody tr")).toHaveCount(10);
  await capture("technologies");
  await p.getByLabel("Search records").fill("legacy.violet");
  await p.getByLabel("Category", { exact: true }).selectOption("Library");
  await click("legacy.violet.example");
  await expect(p.locator("dialog")).toContainText("Debian demo");
  await expect(p.locator("pre")).toHaveCount(1);
  await capture("technology-detail");
  await p.keyboard.press("Escape");
  await p.setViewportSize({ width: 390, height: 844 });
  for (const path of ["technologies", "vulnerabilities"]) {
    await p.goto("/" + path);
    await expect(p.locator("tbody tr").first()).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
    await capture(path + "-mobile");
    await p.locator("tbody button").first().click();
    expect(
      await p
        .locator("dialog")
        .evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBeTruthy();
    await capture(path + "-mobile-detail");
  }
});
