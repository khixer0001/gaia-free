// @ts-check
import { test, expect } from '@playwright/test';

/**
 * Debug test to investigate the Scene Inspector campaign dropdown issue.
 * The dropdown shows UUIDs instead of campaign names.
 *
 * Requires VITE_DEV_BYPASS_AUTH=true and DISABLE_AUTH=true on backend.
 */

test.describe('Scene Inspector Campaign Dropdown Debug', () => {
  test('should show campaign names in dropdown, not UUIDs', async ({ page }) => {
    // Track relevant API requests
    /** @type {Array<{url: string, status: number, data: unknown}>} */
    const apiResponses = [];
    page.on('response', async response => {
      const url = response.url();
      if (url.includes('/api/admin/campaigns') || url.includes('/api/simple-campaigns') || url.includes('/api/admin/scenes')) {
        console.log(`[RESPONSE] ${response.status()} ${url}`);
        try {
          const data = await response.json();
          apiResponses.push({ url, status: response.status(), data });
          if (url.includes('/api/admin/campaigns')) {
            console.log(`[CAMPAIGNS DATA] Sample:`, JSON.stringify(Array.isArray(data) ? data.slice(0, 2) : data, null, 2).slice(0, 1000));
          }
        } catch (e) {
          console.log(`[RESPONSE] Could not parse JSON: ${e}`);
        }
      }
    });

    // Navigate to the page
    console.log('\n=== Navigating to /admin/scenes ===');
    await page.goto('/admin/scenes');

    // Wait for the page to fully load
    await page.waitForLoadState('networkidle');
    await page.waitForTimeout(3000);

    // Take screenshot
    await page.screenshot({ path: '/tmp/scene_inspector_debug.png', fullPage: true });
    console.log('Screenshot saved to /tmp/scene_inspector_debug.png');

    // Check the dropdown
    console.log('\n=== Checking Dropdown ===');
    const dropdown = page.locator('select').first();

    if (await dropdown.count() > 0) {
      const options = await dropdown.locator('option').allTextContents();
      console.log('Dropdown options:');
      options.forEach((opt, i) => console.log(`  ${i}: "${opt}"`));

      // Check if options look like UUIDs
      const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
      const truncatedUuidPattern = /^[0-9a-f]{8}\.\.\.$/i;

      options.forEach((opt, i) => {
        if (i === 0) return; // Skip "All Campaigns"
        if (uuidPattern.test(opt) || truncatedUuidPattern.test(opt)) {
          console.log(`  WARNING: Option ${i} looks like a UUID: "${opt}"`);
        }
      });
    } else {
      console.log('No dropdown found on page!');
    }

    // Check the campaign headers in the scene list
    console.log('\n=== Campaign Headers in Scene List ===');
    const headers = await page.locator('.uppercase.tracking-wide').allTextContents();
    headers.slice(0, 5).forEach((h, i) => console.log(`  ${i}: "${h}"`));

    // Log API responses received
    console.log('\n=== API Responses Received ===');
    apiResponses.forEach(r => {
      console.log(`  ${r.status} ${r.url}`);
    });

    // Verify that campaign names are shown (not UUIDs)
    if (await dropdown.count() > 0) {
      const allOptions = await dropdown.locator('option').allTextContents();
      const campaignOptions = allOptions.slice(1); // Skip "All Campaigns"

      if (campaignOptions.length > 0) {
        // At least one option should not look like a UUID
        const hasRealName = campaignOptions.some(opt => {
          const isUuid = /^[0-9a-f-]{8,}/.test(opt);
          return !isUuid && opt.length > 3;
        });

        expect(hasRealName, 'Expected at least one campaign to have a readable name, not UUID').toBe(true);
      }
    }
  });
});
