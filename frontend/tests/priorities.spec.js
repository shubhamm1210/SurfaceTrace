import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 940 },
  baseURL: "http://127.0.0.1:5173",
});
test("risk queue, evidence and workflow", async ({ page: p }) => {
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const button = (name) => p.getByRole("button", { name, exact: true });
  const shot = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../docs/screenshots/risk-" + name + ".png",
      fullPage: !(await p.locator("dialog").count()),
    });
  };
  await p.goto("/priorities");
  await button("Calculate priorities").click();
  await expect(p.getByText(/records assessed/)).toBeVisible();
  await expect(p.locator("tbody tr")).toHaveCount(10);
  await shot("queue");
  await p
    .getByLabel("Category", { exact: true })
    .selectOption("Affected software");
  await expect(p.locator("tbody tr")).toHaveCount(4);
  await p.locator("tbody button").first().click();
  await expect(p.locator("dialog")).toContainText("Factor contributions");
  await shot("detail");
  const status = p.getByLabel("Change status");
  const initial = await status.inputValue();
  const next = initial === "Under review" ? "Acknowledged" : "Under review";
  await status.selectOption(next);
  await expect(p.getByText("Review status saved")).toBeVisible();
  await p.locator("tbody button").first().click();
  await expect(status).toHaveValue(next);
  await status.selectOption(initial);
  await expect(p.locator("dialog")).toHaveCount(0);
  await p.setViewportSize({ width: 390, height: 844 });
  await p
    .getByLabel("Priority", { exact: true })
    .selectOption("Review required");
  await p.getByLabel("Applicability", { exact: true }).selectOption("Affected");
  await shot("mobile");
  await p.locator("tbody button").first().click();
  await expect(p.locator("dialog")).toContainText("Exposure");
  await shot("mobile-detail");
  expect(
    await p.locator("dialog").evaluate((e) => e.scrollWidth <= e.clientWidth),
  ).toBeTruthy();
  await p.getByText("Evidence and provenance").click();
  await expect(p.locator("dialog pre")).toContainText("component");
  await button("Close").click();
  await p.setViewportSize({ width: 1440, height: 940 });
  await p.goto("/");
  await expect(p.getByText("Pending reviews", { exact: false })).toBeVisible();
  await shot("overview");
  expect(errors).toEqual([]);
});
