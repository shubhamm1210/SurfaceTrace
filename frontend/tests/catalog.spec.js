import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 900 },
  baseURL: "http://127.0.0.1:5173",
});
test("service catalogue, declarations and website exposure", async ({
  page: p,
}) => {
  const button = (name) => p.getByRole("button", { name, exact: true });
  const capture = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../docs/screenshots/" + name + ".png",
      fullPage: !(await p.locator("dialog").count()),
    });
  };
  await p.goto("/apis");
  await button("Process inventory").click();
  await expect(p.getByText(/Completed · .*0 errors/)).toBeVisible();
  await expect(p.locator("tbody tr")).toHaveCount(10);
  await p.reload();
  await expect(button("POST /accounts")).toBeVisible();
  await capture("apis");
  await p.getByLabel("Protocol", { exact: true }).selectOption("SOAP");
  await expect(p.locator("tbody tr")).toHaveCount(2);
  await button("Clear").click();
  await p
    .getByLabel("Documentation", { exact: true })
    .selectOption("Observed only");
  await expect(p.locator("tbody tr")).toHaveCount(2);
  await p.getByLabel("Protocol", { exact: true }).selectOption("GraphQL");
  await button("Query.hours").click();
  await expect(p.getByRole("dialog")).toContainText("Potentially undocumented");
  await expect(p.locator("pre")).toHaveCount(1);
  await button("Close").click();
  await button("Clear").click();
  await p.getByLabel("Authentication", { exact: true }).selectOption("API key");
  await button("POST /accounts").click();
  await expect(p.getByRole("dialog")).toContainText("Authentication mismatch");
  await expect(p.getByRole("dialog")).toContainText("Version mismatch");
  await expect(p.locator("pre")).toHaveCount(2);
  await capture("api-detail");
  await button("Close").click();
  await p.getByRole("link", { name: "Website Inventory" }).click();
  await expect(p.locator("tbody tr")).toHaveCount(6);
  await capture("websites");
  await p.getByLabel("Environment", { exact: true }).selectOption("UAT");
  await button("Acceptance portal").click();
  await expect(p.getByRole("dialog")).toContainText("Environment rationale");
  await expect(p.locator("pre")).toHaveCount(1);
  await capture("website-detail");
  await p.keyboard.press("Escape");
  await p.goto("/assets");
  await p.getByLabel("Search records").fill("legacy.violet");
  await button("legacy.violet.example").click();
  await expect(p.getByRole("dialog")).toContainText("Contradictory");
  await capture("environment");
  await p.setViewportSize({ width: 390, height: 844 });
  for (const name of ["apis", "websites"]) {
    await p.goto("/" + name);
    await expect(p.locator("tbody tr").first()).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
    await capture(name + "-mobile");
    await p.locator("tbody button").first().click();
    await expect(p.locator("pre").first()).toBeVisible();
    expect(
      await p.locator("dialog").evaluate((e) => e.scrollWidth <= e.clientWidth),
    ).toBeTruthy();
    await capture(name + "-drawer-mobile");
  }
});
