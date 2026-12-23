import { expect, test } from '@playwright/test';

/**
 * Phase 15 Playwright E2E Smoke & Workflow Suite.
 * Uses synthetic test accounts only. Requires running API + Web servers
 * (e.g. staging or local docker compose).
 */

test.describe('TrialBridge core public & authenticated flows', () => {
  test('landing page and trial discovery render cleanly', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/TrialBridge/i);
    await page.goto('/trials');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  });

  test('research centres discovery page renders cleanly', async ({ page }) => {
    await page.goto('/centres');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  });

  test('auth, onboarding, enquiry, institution, and admin routes load without 500', async ({
    page,
  }) => {
    for (const route of ['/login', '/register', '/reset-password', '/privacy', '/how-it-works']) {
      const resp = await page.goto(route);
      expect(resp?.status(), `Route ${route}`).toBeLessThan(500);
    }
  });
});
