// Optional local Chrome check using an existing Playwright installation.
const assert = require('node:assert/strict');
const { chromium } = require(process.env.AEGIS_PLAYWRIGHT);
async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.AEGIS_TEST_CHROME, chromiumSandbox: true, headless: true,
  });
  try {
    const origin = process.argv[2];
    const page = await browser.newPage({
      httpCredentials: {username: 'viewer', password: process.env.AEGIS_TEST_VIEW_PASSWORD, origin},
      viewport: {width: 390, height: 844},
    });
    await page.route('**/*', route => new URL(route.request().url()).origin === origin
      ? route.continue() : route.abort());
    await page.goto(origin);
    await page.keyboard.press('Tab');
    assert.equal(await page.locator(':focus').innerText(), 'Skip to content');
    await page.keyboard.press('Enter');
    assert.equal(await page.locator(':focus').getAttribute('id'), 'main');
    await page.keyboard.press('Tab');
    assert.match(await page.locator(':focus').innerText(), /^Incident /);
    await page.keyboard.press('Enter');
    await page.waitForURL('**/targets/*');
    const audit = page.locator('details').filter({has: page.getByText('Audit history', {exact:true})});
    for (let i=0; i<10 && await page.evaluate(()=>document.activeElement?.textContent)!=='Audit history'; i++) {
      await page.keyboard.press('Tab');
    }
    assert.equal(await page.locator(':focus').innerText(),'Audit history');
    assert.equal(await audit.getAttribute('open'), null);
    await page.keyboard.press('Space');
    assert.notEqual(await audit.getAttribute('open'), null);
    assert.ok(await page.getByRole('table', {name:'Recorded transitions'}).isVisible());
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    assert.ok(await audit.getByText('TARGET_COMMIT', {exact:true}).isVisible());
    await page.goBack();
    assert.ok(await page.getByRole('heading',{name:'Incidents',exact:true}).isVisible());
  } finally { await browser.close(); }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
