const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const baseUrl = process.env.BASE_URL || 'http://127.0.0.1:58893';

async function probeLabel(page, name) {
  const label = page.locator('.orbit-item').filter({ hasText: name });
  await label.waitFor();
  const box = await label.boundingBox();
  assert(box, `${name} has no rendered bounding box`);

  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.waitForTimeout(100);

  const hit = await page.evaluate(({ x, y }) => {
    const target = document.elementFromPoint(x, y);
    return {
      hover: target?.matches(':hover') || false,
      text: target?.textContent?.trim() || '',
      className: typeof target?.className === 'string' ? target.className : ''
    };
  }, { x: box.x + box.width / 2, y: box.y + box.height / 2 });

  assert.equal(hit.hover, true, `${name} is not under its own hit target`);
  assert.match(hit.className, /orbit-item/, `${name} is covered by ${hit.text}`);
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    for (const viewport of [
      { width: 3000, height: 900, scale: 1 },
      { width: 3000, height: 900, scale: 1.33 },
      { width: 1440, height: 900, scale: 1 },
      { width: 800, height: 900, scale: 1 }
    ]) {
      const context = await browser.newContext({ viewport: { width: viewport.width, height: viewport.height } });
      const page = await context.newPage();
      const client = await context.newCDPSession(page);
      await page.goto(`${baseUrl}/work/`, { waitUntil: 'networkidle' });
      await page.waitForSelector('.orbit-item');
      await client.send('Emulation.setPageScaleFactor', { pageScaleFactor: viewport.scale });

      await probeLabel(page, 'Learning');
      await probeLabel(page, 'Architecture');
      await probeLabel(page, 'Developer tools');

      await page.locator('.orbit-item', { hasText: /^Learning$/ }).focus();
      const outline = await page.locator('.orbit-item', { hasText: /^Learning$/ }).evaluate(el => getComputedStyle(el).outlineStyle);
      assert.notEqual(outline, 'none');

      const learningFilter = page.locator('.facet-bar button', { hasText: /^Learning$/ });
      await learningFilter.click();
      await page.waitForTimeout(100);
      assert.equal(await learningFilter.evaluate(el => el.classList.contains('active')), true);

      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
      assert.equal(overflow, false, 'horizontal overflow introduced');
      await context.close();
    }

    const reducedContext = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      reducedMotion: 'reduce'
    });
    const reducedPage = await reducedContext.newPage();
    await reducedPage.goto(`${baseUrl}/work/`, { waitUntil: 'networkidle' });
    await probeLabel(reducedPage, 'Learning');
    await reducedContext.close();

    const midContext = await browser.newContext({ viewport: { width: 900, height: 900 } });
    const midPage = await midContext.newPage();
    await midPage.goto(`${baseUrl}/work/`, { waitUntil: 'networkidle' });
    await midPage.waitForSelector('.hero-copy');
    for (const point of [{ x: 580, y: 484 }, { x: 657, y: 460 }]) {
      const midHit = await midPage.evaluate(({ x, y }) => {
        const target = document.elementFromPoint(x, y);
        return typeof target?.className === 'string' ? target.className : '';
      }, point);
      assert.doesNotMatch(midHit, /orbit-item/, 'orbit button intercepts hero text at mid-width');
    }
    await midContext.close();
  } finally {
    await browser.close();
  }
})();
