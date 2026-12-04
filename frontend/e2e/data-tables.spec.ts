import { expect, test, type Page } from "@playwright/test";

async function waitForApp(page: Page) {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Data Tables" })).toBeVisible();
  await expect(page.locator(".dataset-btn")).not.toContainText(
    "Select a dataset",
    { timeout: 45_000 },
  );
}

async function openDataTables(page: Page) {
  await page.getByRole("button", { name: "Data Tables" }).click();
  await expect(page.getByRole("heading", { name: "Data Tables" })).toBeVisible();
  await expect(page.locator(".data-grid tbody input").first()).toBeVisible();
}

function relativeLuminance(rgb: string): number {
  const parts = rgb.match(/\d+(\.\d+)?/g)?.slice(0, 3).map(Number) ?? [0, 0, 0];
  const [r, g, b] = parts.map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

test.describe.serial("data tables", () => {
  test("opening Data Tables never changes the active dataset", async ({ page }) => {
    await waitForApp(page);
    const before = await page.locator(".dataset-btn").innerText();

    await openDataTables(page);
    const tableSelect = page.locator('select[aria-label="Saved data table"]');
    await expect(tableSelect).toBeVisible();
    await expect(tableSelect).toHaveValue(/^t_/);
    const tableId = await tableSelect.inputValue();

    await page.getByRole("button", { name: "Data", exact: true }).click();
    await expect(page.locator(".dataset-btn")).toContainText(before.split("\n")[0]);

    await openDataTables(page);
    await expect(tableSelect).toHaveValue(tableId);
  });

  test("cells are legible and blocks paste into the grid", async ({ page }) => {
    page.on("dialog", (dialog) => void dialog.accept());
    await waitForApp(page);
    await openDataTables(page);
    await page.getByRole("button", { name: "Column", exact: true }).click();

    const first = page.locator(".data-grid tbody input").first();
    const colors = await first.evaluate((el) => {
      const style = getComputedStyle(el);
      return { background: style.backgroundColor, color: style.color };
    });
    const contrast =
      (Math.max(relativeLuminance(colors.background), relativeLuminance(colors.color)) + 0.05) /
      (Math.min(relativeLuminance(colors.background), relativeLuminance(colors.color)) + 0.05);
    expect(contrast).toBeGreaterThan(4.5);

    await first.evaluate((el) => {
      const dt = new DataTransfer();
      dt.setData("text/plain", "10\t11\n12\t13");
      el.dispatchEvent(
        new ClipboardEvent("paste", {
          clipboardData: dt,
          bubbles: true,
          cancelable: true,
        }),
      );
    });
    await expect(first).toHaveValue("10");
    await expect(page.locator(".data-grid tbody input").nth(1)).toHaveValue("11");
    await expect(page.getByText(/Pasted 2 × 2 cells/)).toBeVisible();

    await first.fill("abc");
    await expect(first).toHaveClass(/invalid/);
    await expect(page.locator(".sec-error").first()).toContainText(/not a number/i);
  });

  test("grouped replicates, configured analyses and summary", async ({ page }) => {
    page.on("dialog", (dialog) => void dialog.accept());
    await waitForApp(page);
    await openDataTables(page);

    await page.getByRole("button", { name: "Grouped", exact: true }).click();
    await expect(page.getByText("Rep 1", { exact: true }).first()).toBeVisible();
    await page.locator(".reps-field input").fill("3");
    await page.locator(".reps-field input").dispatchEvent("change");
    await expect(page.getByText("Rep 3", { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "Replicate summary" })).toBeVisible();
    await expect(page.locator(".config-btn").first()).toBeVisible();

    await page.locator(".config-btn").first().click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText("Data mapping")).toBeVisible();
    await dialog.locator('input[type="number"]').first().fill("0.01");
    await dialog.getByRole("button", { name: "Save and rerun" }).click();
    await expect(dialog).toBeHidden();
    await expect(page.getByText(/Updated/)).toBeVisible();

    await expect
      .poll(
        () =>
          page.evaluate(async () => {
            const rows = await (await fetch("http://127.0.0.1:8765/api/tables")).json();
            return rows[0]?.table?.analysisParams?.two_way_anova?.alpha;
          }),
        { timeout: 10_000 },
      )
      .toBe(0.01);
  });

  test("XY replicates, nested layout and cell styling", async ({ page }) => {
    page.on("dialog", (dialog) => void dialog.accept());
    await waitForApp(page);
    await openDataTables(page);

    await page.getByRole("button", { name: "XY", exact: true }).click();
    await expect(page.getByText("Rep 1", { exact: true }).first()).toBeVisible();
    await page.locator(".reps-field input").fill("2");
    await page.locator(".reps-field input").dispatchEvent("change");
    await expect(page.getByText("Rep 2", { exact: true }).first()).toBeVisible();

    const first = page.locator(".data-grid tbody input").first();
    await first.click();
    await page.getByRole("button", { name: "Bold selected cells" }).click();
    await expect(first).toHaveCSS("font-weight", "700");

    await page.getByRole("button", { name: "Nested", exact: true }).click();
    await expect(
      page.getByText("Descriptives by outer / inner level", { exact: true }).first(),
    ).toBeVisible();
  });

  test("Parts of whole and Multiple variables produce analyses", async ({ page }) => {
    page.on("dialog", (dialog) => void dialog.accept());
    await waitForApp(page);
    await openDataTables(page);

    await page.getByRole("button", { name: "Parts of whole", exact: true }).click();
    await expect(page.getByText("Goodness-of-fit G-test", { exact: true }).first()).toBeVisible();

    await page.getByRole("button", { name: "Multiple variables", exact: true }).click();
    await expect(page.getByText("Correlation matrix", { exact: true }).first()).toBeVisible();
  });
});
