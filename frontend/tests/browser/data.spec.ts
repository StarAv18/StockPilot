import { expect, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

const header = 'date,sku_id,location_id,units_sold,currency\n';
const sales = header + '2025-01-03,ABC,SHOP,5,USD\n2025-01-01,ABC,SHOP,0,USD\n';

test('demo renders computed history, SKU selection and mobile workspace', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/data');
  await page.getByRole('button', { name: 'Load demo' }).click();
  await expect(page.getByText('Synthetic demo loaded. 3,600 validated rows.')).toBeVisible();
  await expect(page.getByRole('img', { name: /Daily units sold for SKU-001 at LOC-1/ })).toBeVisible();
  await expect(page.locator('.recharts-line-curve')).toBeVisible();
  await page.getByLabel('SKU and location').selectOption({ label: 'SKU-004 · LOC-2' });
  await expect(page.getByRole('img', { name: /Daily units sold for SKU-004 at LOC-2/ })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Operating inputs' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  if (process.env.CAPTURE_SCREENSHOTS) {
    await mkdir('../docs/screenshots', { recursive: true });
    await page.screenshot({ path: '../docs/screenshots/day-02-data-mobile.png', fullPage: true });
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.screenshot({ path: '../docs/screenshots/day-02-data-desktop.png', fullPage: true });
  }
});

test('upload persists across navigation, rejects invalid replacement and resets', async ({ page, browser }) => {
  await page.goto('/data');
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('link', { name: 'Sales template' }).click();
  expect((await downloadPromise).suggestedFilename()).toBe('stockpilot-sales-template.csv');
  const file = page.getByLabel('Sales CSV', { exact: true });
  await file.setInputFiles({ name: 'sales.csv', mimeType: 'text/csv', buffer: Buffer.from(sales) });
  await page.getByRole('button', { name: 'Validate and load' }).click();
  await expect(page.getByText('Uploaded sales loaded. 2 validated rows.')).toBeVisible();
  await expect(page.getByText('1 missing dates', { exact: true })).toBeVisible();
  const workspace = await page.evaluate(() => sessionStorage.getItem('stockpilot.workspace'));
  expect(workspace).toBeTruthy();

  const stranger = await browser.newContext();
  const otherPage = await stranger.newPage();
  await otherPage.goto('/data');
  const denied = await otherPage.evaluate(async id => {
    const response = await fetch(`/api/v1/workspaces/${id}/summary`);
    return response.status;
  }, workspace);
  expect(denied).toBe(404);
  await stranger.close();

  await file.setInputFiles({ name: 'bad.csv', mimeType: 'text/csv', buffer: Buffer.from(sales + '2025-01-01,ABC,SHOP,9,USD\n') });
  await page.getByRole('button', { name: 'Validate and load' }).click();
  await expect(page.getByRole('alert')).toContainText('row 4');
  await expect(page.getByRole('alert')).toContainText('Duplicate date, SKU and location.');
  await expect(page.getByRole('img', { name: /Daily units sold for ABC at SHOP/ })).toBeVisible();

  await page.getByRole('navigation').getByRole('link', { name: 'Overview' }).click();
  await expect(page.getByRole('img', { name: /Daily units sold for ABC at SHOP/ })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('img', { name: /Daily units sold for ABC at SHOP/ })).toBeVisible();
  page.once('dialog', dialog => dialog.accept());
  await page.getByRole('button', { name: 'Reset', exact: true }).click();
  await expect(page.getByText('No sales history loaded')).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('stockpilot.workspace'))).toBeNull();
});
