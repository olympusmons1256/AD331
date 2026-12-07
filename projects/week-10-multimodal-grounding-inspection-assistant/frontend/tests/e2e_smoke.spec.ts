// Intended Playwright smoke test. Install @playwright/test and run with `npx playwright test`.
import { test, expect } from "@playwright/test";

test("dashboard renders", async ({ page }) => {
  await page.goto(process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000");
  await expect(page.getByText("FieldSight Grounding")).toBeVisible();
  await expect(page.getByText("Inspection input")).toBeVisible();
  await expect(page.getByText("Live analysis")).toBeVisible();
});
