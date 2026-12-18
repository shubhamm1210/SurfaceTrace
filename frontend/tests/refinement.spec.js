import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  baseURL: "http://127.0.0.1:5173",
  viewport: { width: 1366, height: 768 },
});

test("overview opens the same pending records and changes band in place", async ({
  page,
}) => {
  const queue = await (
    await page.request.get("http://127.0.0.1:8000/priorities")
  ).json();
  const count = queue.filter(
    (r) => r.status !== "Resolved" && r.band !== "Not applicable",
  ).length;
  await page.goto("/");
  const pending = page.locator('a[href="/priorities?focus=pending"]');
  await expect(pending.locator("strong")).toHaveText(String(count));
  await pending.click();
  await expect(page.locator(".dataGrid")).toContainText("of " + count);
  await page.locator('a[href="/priorities?band=High"]').click();
  await expect(page.getByLabel("Priority", { exact: true })).toHaveValue(
    "High",
  );
  await page.getByText("Show all priorities").click();
  await expect(page.locator(".dataGrid")).toContainText("of " + queue.length);
});

test("unavailable local review preserves the original priority", async ({
  page,
}) => {
  await page.route("**/assistance/health", (r) => r.abort());
  await page.route("**/assistance/review", (r) => r.abort());
  await page.goto("/priorities");
  await page.locator("tbody button").first().click();
  const panel = page.locator(".localReview");
  await expect(panel).toContainText("Model unavailable");
  await panel.getByRole("button", { name: "Explain priority" }).click();
  await expect(panel).toContainText("original decision retained");
  await expect(page.getByLabel("Change status")).toBeVisible();
});

test("mobile inventory and structured evidence stay readable", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of ["/websites", "/evidence"]) {
    await page.goto(route);
    await expect(page.locator("tbody button").first()).toBeVisible();
    if (route === "/websites")
      await expect(page.locator(".mobileExposure").first()).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBe(0);
    await page.locator("tbody button").first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
  }
});
