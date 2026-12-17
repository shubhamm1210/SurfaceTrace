import { test, expect } from "@playwright/test";
test.use({
  channel: "chrome",
  viewport: { width: 1440, height: 900 },
  baseURL: "http://127.0.0.1:5173",
});
test("pinned multi-format inventory and public advisory evidence", async ({
  page: p,
}) => {
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const button = (name) => p.getByRole("button", { name, exact: true });
  const capture = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../docs/screenshots/" + name + ".png",
      fullPage: !(await p.locator("dialog").count()),
    });
  };
  await p.goto("/vulnerabilities");
  await button("Compare inventory").click();
  await expect(p.getByText("Inventory comparison complete")).toBeVisible();
  await expect(
    p.locator("details.sourceStatus:not(.localReview) > summary"),
  ).toContainText("20 advisories");
  await expect(p.locator("tbody tr")).toHaveCount(10);
  await p.reload();
  await expect(
    p.locator("details.sourceStatus:not(.localReview) > summary"),
  ).toContainText("20 advisories");
  await capture("package-reviews");
  await p.getByLabel("Technology", { exact: true }).selectOption("pillow");
  await expect(p.locator("tbody tr")).toHaveCount(4);
  await p.locator("tbody button").first().click();
  await expect(p.getByRole("dialog")).toContainText("Conflicts");
  await expect(p.locator("pre")).toContainText("otherVersion");
  await capture("package-conflict");
  await button("Close").click();
  await button("Clear").click();
  await p.getByLabel("Source", { exact: true }).selectOption("cyclonedx");
  await p.locator("tbody button").first().click();
  await expect(p.getByRole("dialog")).toContainText("OSV retrieved");
  await expect(p.locator("pre")).toContainText("CycloneDX");
  await p
    .getByRole("heading", { name: "Public advisory" })
    .evaluate((el) => el.scrollIntoView());
  await capture("package-advisory");
  await button("Close").click();
  await p.goto("/technologies");
  await expect(p.locator("tbody tr")).toHaveCount(9);
  await expect(
    p.locator("details.sourceStatus:not(.localReview) > summary"),
  ).toContainText("20 advisories");
  await capture("components");
  await p.getByLabel("Ecosystem", { exact: true }).selectOption("npm");
  await expect(p.locator("tbody tr")).toHaveCount(3);
  await p.setViewportSize({ width: 390, height: 844 });
  for (const path of ["technologies", "vulnerabilities"]) {
    await p.goto("/" + path);
    await expect(
      p.locator("details.sourceStatus:not(.localReview) > summary"),
    ).toContainText("20 advisories");
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
    await capture("expanded-" + path + "-mobile");
    await p.locator("tbody button").first().click();
    expect(
      await p.locator("dialog").evaluate((e) => e.scrollWidth <= e.clientWidth),
    ).toBeTruthy();
    await capture("expanded-" + path + "-drawer");
  }
  expect(errors).toEqual([]);
});
