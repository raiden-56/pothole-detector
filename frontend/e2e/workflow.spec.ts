import { expect, type Page, test } from '@playwright/test';

/** Full journey: citizen reports → admin verifies → assigns → repairs with before/after → citizen sees "Repaired". */

// 1x1 JPEG is rejected by nothing in the pipeline but carries no damage; use a real photo via E2E_PHOTO for model runs.
const PHOTO = Buffer.from(
  '/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA=',
  'base64',
);
const CITIZEN = { email: 'citizen@demo.smartroad.local', password: 'DemoCitizen123' };
const ADMIN = { email: 'admin@demo.smartroad.local', password: 'DemoAdmin123' };

async function login(page: Page, who: { email: string; password: string }) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(who.email);
  await page.getByLabel('Password').fill(who.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
}

test('report → verify → assign → repair → citizen notified', async ({ page, browser }) => {
  await login(page, CITIZEN);
  await page.getByRole('link', { name: 'Report damage' }).first().click();
  await page.getByTestId('upload-input').setInputFiles({ name: 'road.jpg', mimeType: 'image/jpeg', buffer: PHOTO });
  await page.getByRole('button', { name: 'Submit report' }).click();
  await expect(page.getByText(/SR-\d{4}-\d{6}/)).toBeVisible();
  await expect(page.getByText('Under review').first()).toBeVisible({ timeout: 30_000 });
  const reportUrl = page.url();
  const reportId = reportUrl.split('/').pop();

  const adminCtx = await browser.newContext();
  const admin = await adminCtx.newPage();
  await login(admin, ADMIN);
  await admin.goto(`/admin/reports/${reportId}`);
  await admin.getByRole('button', { name: 'Verify damage' }).click();
  await admin.getByRole('button', { name: 'Verify', exact: true }).click();
  await admin.getByRole('button', { name: 'Assign maintenance' }).click();
  await admin.getByLabel('Team').click();
  await admin.getByRole('option').first().click();
  await admin.getByRole('button', { name: 'Create task' }).click();
  await expect(admin.getByText(/Task #\d+/)).toBeVisible();

  await admin.getByLabel('Change status').click();
  await admin.getByRole('option', { name: 'Start work' }).click();
  await admin.getByRole('button', { name: 'Save update' }).click();
  await admin.getByLabel('Change status').click();
  await admin.getByRole('option', { name: 'Mark completed' }).click();
  await admin.getByRole('button', { name: 'Save update' }).click();
  await admin.getByLabel('Type').click();
  await admin.getByRole('option', { name: 'After photo' }).click();
  await admin.locator('input[type=file]').setInputFiles({ name: 'after.jpg', mimeType: 'image/jpeg', buffer: PHOTO });
  await admin.getByRole('button', { name: 'Save update' }).click();
  await admin.getByRole('button', { name: 'Approve repair' }).click();
  await expect(admin.getByText('Repaired').first()).toBeVisible();

  await page.reload();
  await expect(page.getByText('Repaired').first()).toBeVisible();
  await page.goto('/notifications');
  await expect(page.getByText(/repaired/i).first()).toBeVisible();
});

test('anonymous report gives a working tracking link', async ({ page }) => {
  await page.goto('/report');
  await page.getByTestId('upload-input').setInputFiles({ name: 'road.jpg', mimeType: 'image/jpeg', buffer: PHOTO });
  await page.getByRole('button', { name: 'Submit report' }).click();
  await page.getByRole('link', { name: 'Track now' }).click();
  await expect(page.getByText(/SR-\d{4}-\d{6}/)).toBeVisible();
});
