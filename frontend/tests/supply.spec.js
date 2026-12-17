import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  baseURL: "http://127.0.0.1:5173",
  viewport: { width: 1440, height: 960 },
});
test("fictional providers and component impact paths", async ({ page: p }) => {
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const button = (name) => p.getByRole("button", { name, exact: true });
  const capture = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../docs/screenshots/supply-" + name + ".png",
      fullPage: !(await p.locator("dialog").count()),
    });
  };
  await p.goto("/vendors");
  await button("Process supply chain").click();
  await expect(p.locator("tbody tr")).toHaveCount(9);
  await capture("providers");
  await p.getByLabel("Verification", { exact: true }).selectOption("Inferred");
  await expect(button("Orchid Edge")).toBeVisible();
  await button("Clear").click();
  await p.getByLabel("Search records").fill("Mallow");
  await button("Mallow Compute").click();
  await p.locator("dialog summary").first().click();
  await expect(p.locator("dialog pre").first()).toBeVisible();
  await capture("provider");
  await button("View connections").click();
  await expect(p.locator(".chainCanvas canvas").first()).toBeAttached();
  await p.getByLabel("Relationship", { exact: true }).selectOption("Inferred");
  await p.getByLabel("Relationship", { exact: true }).selectOption("");
  await p.getByLabel("Search nodes").fill("www.violet");
  await button("www.violet.example").click();
  await button("Fit").click();
  await p.locator(".chainCanvas").click({ position: { x: 25, y: 25 } });
  await capture("graph");
  await button("Impact").click();
  await p.getByLabel("Review status").selectOption("Potential impact");
  await expect(p.locator("tbody tr")).toHaveCount(8);
  await p.locator("tbody button").first().click();
  await capture("impact");
  await button("Highlight path").click();
  await expect(button("Exit path")).toBeVisible();
  await button("Fit").click();
  await capture("path");
  await p.setViewportSize({ width: 390, height: 844 });
  await button("Fit").click();
  await capture("mobile");
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await button("Providers").click();
  await capture("providers-mobile");
  expect(errors).toEqual([]);
});
