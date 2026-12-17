import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 900 },
  baseURL: "http://127.0.0.1:5173",
});
test("local evidence and verified drawer reviews", async ({ page: p }) => {
  test.setTimeout(420000);
  const button = (name) => p.getByRole("button", { name, exact: true });
  const live = process.env.SURFACETRACE_LIVE_AI === "1";
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto("/vulnerabilities");
  await button("Compare inventory").click();
  await expect(p.getByText("Inventory comparison complete")).toBeVisible();
  await p.getByText("Search local evidence", { exact: true }).click();
  await p
    .getByLabel("Evidence query")
    .fill("Software package version conflict");
  await button("Find evidence").click();
  if (live) {
    await expect(p.locator(".localReview article")).toHaveCount(3, {
      timeout: 120000,
    });
    await p.screenshot({ path: "../docs/screenshots/ai-search.png" });
  } else
    await expect(
      p.locator(".localReview article, .localReview [role=alert]").first(),
    ).toBeVisible({ timeout: 120000 });
  for (const [path, kind] of [
    ["assets", "ownership"],
    ["websites", "environment"],
    ["technologies", "technology"],
    ["vulnerabilities", "advisory"],
  ]) {
    await p.goto("/" + path);
    if (path === "assets")
      await p.getByLabel("Search records").fill("mail.violet.example");
    if (path === "vulnerabilities")
      await p.getByLabel("Technology", { exact: true }).selectOption("pillow");
    await p.locator("tbody button").first().click();
    const control = button("Explain " + kind);
    await expect(control).toBeVisible();
    if (live) {
      await control.click();
      const status = p.locator("dialog .localReview [role=status]").first();
      await expect(status).toContainText(/References checked|Output rejected/, {
        timeout: 115000,
      });
      console.log(kind, await status.innerText());
      if (kind === "advisory")
        await expect(status).toContainText("References checked");
      await p.screenshot({ path: "../docs/screenshots/ai-" + kind + ".png" });
    }
    await button("Close").click();
  }
  expect(errors).toEqual([]);
});
