const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();

  // Listen to console messages
  page.on('console', msg => {
    console.log(`[CONSOLE ${msg.type()}]`, msg.text());
  });

  // Listen to network requests
  page.on('response', response => {
    const url = response.url();
    if (url.includes('/api/admin/campaigns') || url.includes('/api/simple-campaigns')) {
      console.log(`[NETWORK] ${response.status()} ${url}`);
      response.json().then(data => {
        console.log(`[RESPONSE DATA] ${JSON.stringify(data).slice(0, 500)}...`);
      }).catch(() => {});
    }
  });

  console.log('Navigating to admin/scenes...');
  await page.goto('http://localhost:3000/admin/scenes', { waitUntil: 'networkidle' });

  // Wait for page to load
  await page.waitForTimeout(3000);

  // Check dropdown content
  const dropdown = await page.locator('select').first();
  const options = await dropdown.locator('option').allTextContents();
  console.log('\n=== DROPDOWN OPTIONS ===');
  options.forEach((opt, i) => console.log(`${i}: ${opt}`));

  // Check if campaignNames state has data by looking at what's displayed
  console.log('\n=== CAMPAIGN HEADERS IN LIST ===');
  const headers = await page.locator('.uppercase.tracking-wide').allTextContents();
  headers.slice(0, 5).forEach((h, i) => console.log(`${i}: ${h}`));

  // Take a screenshot
  await page.screenshot({ path: '/tmp/scene_inspector.png', fullPage: true });
  console.log('\nScreenshot saved to /tmp/scene_inspector.png');

  await browser.close();
})();
