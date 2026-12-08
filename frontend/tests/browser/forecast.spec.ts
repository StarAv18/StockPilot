import { expect, test } from '@playwright/test';

test('demo forecast shows chart and responds to horizon changes', async ({ page }) => {
  await page.goto('/data');
  await page.getByRole('button', { name: 'Load demo' }).click();
  await expect(page.getByText('Synthetic demo loaded. 3,600 validated rows.')).toBeVisible();
  await page.getByRole('link', { name: 'Forecasts', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Forecasts', exact: true })).toBeVisible();
  await expect(page.getByLabel('Historical sales and forecast chart')).toBeVisible();
  await page.getByLabel('Horizon').selectOption('7');
  await expect(page.getByLabel('Historical sales and forecast chart')).toBeVisible();
  await expect(page.locator('.recharts-area-area')).toBeVisible();
  await page.getByText('Forecast values', { exact: true }).click();
  await expect(page.locator('details').filter({ hasText: 'Forecast values' }).getByRole('row')).toHaveCount(8);
  await page.getByText('Forecast methodology', { exact: true }).click();
  if (process.env.STOCKPILOT_FORECAST_ARTIFACT) {
    await expect(page.getByText(/Version direct-quantile-v[123]/)).toBeVisible();
    await expect(page.getByRole('region', { name: 'Held-out evaluation' })).toContainText('8,120');
    if (process.env.CAPTURE_SCREENSHOTS === '1') {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({ path: '../docs/screenshots/day-03-forecast-desktop.png', fullPage: true });
      await page.setViewportSize({ width: 390, height: 844 });
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({ path: '../docs/screenshots/day-03-forecast-mobile.png', fullPage: true });
    }
  } else {
    await expect(page.getByText(/Version seasonal-residual-v1/)).toBeVisible();
  }
});
