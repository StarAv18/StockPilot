import { expect, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

test('desktop routes and connected status', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.getByRole('status')).toHaveText('API connected');
  await expect(page.getByText('Not calculated')).toHaveCount(4);
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible();
  await expect(page.locator('.workspace-footer')).toContainText('Made by Aman Kumar IITD');
  if (process.env.CAPTURE_SCREENSHOTS) {
    await mkdir('../docs/screenshots', { recursive: true });
    await page.screenshot({ path: '../docs/screenshots/desktop.png' });
  }

  const navigation = page.getByRole('navigation');
  for (const title of ['Data', 'Forecasts', 'Replenishment', 'Scenario Lab', 'Benchmark', 'Methodology', 'Overview']) {
    await navigation.getByRole('link', { name: title, exact: true }).click();
    await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
    await expect(navigation.getByRole('link', { name: title, exact: true })).toHaveAttribute('aria-current', 'page');
  }
  await page.getByRole('link', { name: 'View data setup' }).click();
  await expect(page.getByRole('heading', { name: 'Data', exact: true })).toBeVisible();
  await page.goto('/methodology');
  await expect(page.getByText(/API version 0.1.0/)).toBeVisible();
  const response = await page.request.get('/api/v1/missing');
  expect(response.status()).toBe(404);
  expect((await response.json()).code).toBe('not_found');
});

test('mobile layout and keyboard drawer', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.getByRole('status')).toHaveText('API connected');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  if (process.env.CAPTURE_SCREENSHOTS) {
    await mkdir('../docs/screenshots', { recursive: true });
    await page.screenshot({ path: '../docs/screenshots/mobile.png', fullPage: true });
  }

  const open = page.getByRole('button', { name: 'Open navigation' });
  await open.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(open).toBeFocused();
  await open.click();
  await page.getByRole('dialog').getByRole('link', { name: 'Forecasts' }).click();
  await expect(page.getByRole('heading', { name: 'Forecasts' })).toBeVisible();
  await expect(page.getByRole('dialog')).toBeHidden();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});

test('status loading, API failure and retry', async ({ page }) => {
  let release: () => void = () => {};
  const gate = new Promise<void>((resolve) => { release = resolve; });
  await page.route('**/api/v1/health', async (route) => {
    await gate;
    await route.fulfill({ status: 500 });
  });
  await page.goto('/');
  await expect(page.getByRole('status')).toHaveText('Checking API…');
  release();
  await expect(page.getByRole('status')).toHaveText('API unavailable');
  await page.unroute('**/api/v1/health');
  await page.getByRole('button', { name: 'Retry API check' }).click();
  await expect(page.getByRole('status')).toHaveText('API connected');
});
