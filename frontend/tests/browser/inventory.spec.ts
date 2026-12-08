import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

test('demo completes plan, scenario, benchmark and private export', async ({ page, browser }) => {
  test.setTimeout(90_000);
  await page.goto('/data');
  await page.getByRole('button', { name: 'Load demo' }).click();
  await expect(page.getByText('Synthetic demo loaded. 3,600 validated rows.')).toBeVisible();
  const nav = page.getByRole('navigation');
  await nav.getByRole('link', { name: 'Forecasts', exact: true }).click();
  await expect(page.getByLabel('Historical sales and forecast chart')).toBeVisible();
  await nav.getByRole('link', { name: 'Replenishment', exact: true }).click();
  await page.getByRole('button', { name: 'Solve plan' }).click();
  await expect(page.getByRole('heading', { name: 'Order recommendations' })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText(/OPTIMAL|FEASIBLE|GREEDY FALLBACK/)).toBeVisible();
  await page.getByRole('searchbox').fill('SKU-005');
  await expect(page.getByRole('region', { name: 'Order recommendation table' }).getByRole('row')).toHaveCount(3);
  if (process.env.STOCKPILOT_INVENTORY_CAPTURES === '1') {
    await page.getByRole('searchbox').clear();
    await page.screenshot({ path: '../docs/screenshots/replenishment.png', fullPage: true });
  }
  await nav.getByRole('link', { name: 'Scenario Lab', exact: true }).click();
  await page.getByLabel('Paths', { exact: true }).fill('2');
  await page.getByLabel('Simulation days').fill('8');
  await page.getByRole('button', { name: 'Apply scenario' }).click();
  await expect(page.getByRole('heading', { name: 'Scenario comparison' })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole('link', { name: 'Export baseline CSV' })).toBeVisible();
  await nav.getByRole('link', { name: 'Benchmark', exact: true }).click();
  await page.getByLabel('Demand source').selectOption('historical');
  await page.getByRole('button', { name: 'Run benchmark' }).click();
  await expect(page.getByRole('heading', { name: 'Policy comparison' })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText(/28 days · 1 observed replay/)).toBeVisible();
  const link = page.getByRole('link', { name: 'Export CSV', exact: true });
  const url = new URL((await link.getAttribute('href'))!, page.url()).href;
  const downloadPromise = page.waitForEvent('download');
  await link.click();
  const downloaded = await downloadPromise;
  const contents = await readFile((await downloaded.path())!, 'utf8');
  expect(contents).toContain('seasonal,operating_cost');
  expect(contents).toContain('probabilistic,operating_cost');
  const outsider = await browser.newContext();
  expect((await outsider.request.get(url)).status()).toBe(404);
  await outsider.close();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  if (process.env.STOCKPILOT_INVENTORY_CAPTURES === '1') {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: '../docs/screenshots/benchmark-mobile.png', fullPage: true });
  }
  await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('dialog').getByRole('link', { name: 'Overview', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Simulated cost delta' })).toBeVisible();
  await expect(page.getByText(/28 days · 1 observed replay/)).toBeVisible();
});
