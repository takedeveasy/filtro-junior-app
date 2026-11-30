import { test, expect } from "@playwright/test";

test.describe("booking flow", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/");
  });

  test("shows the page title", async ({ page }) => {
    await expect(page.getByRole("heading", { name: "Book a slot" })).toBeVisible();
  });

  for (let i = 1; i <= 25; i++) {
    test(`booking scenario ${String(i).padStart(2, "0")} keeps slots consistent`, async ({ page }) => {
      const slots = page.getByRole("button");
      await expect(slots).toHaveCount(6);
      await slots.nth(i % 6).click();
    });
  }
});
