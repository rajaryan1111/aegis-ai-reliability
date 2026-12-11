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
    if (process.argv[3] === 'guest') {
      assert.match(await page.locator(':focus').innerText(), /^Guest incident /);
      await page.keyboard.press('Enter');
      await page.waitForURL('**/targets/*');
      assert.ok(await page.getByRole('heading', {name:'Latest recorded event'}).isVisible());
      const summary = page.locator('summary');
      for (let i=0; i<5 && !(await summary.evaluate(el => el===document.activeElement)); i++) {
        await page.keyboard.press('Tab');
      }
      assert.ok(await summary.evaluate(el => el===document.activeElement));
      await page.keyboard.press('Space');
      const events = JSON.parse(process.argv[4]);
      const journal = page.getByRole('table', {name:'Journal transitions'});
      assert.ok(await journal.isVisible());
      const entries = journal.locator('tbody tr');
      assert.deepEqual(await entries.locator('td:nth-child(2)').allTextContents(), events);
      assert.equal(await page.getByRole('heading', {name:'Latest recorded event'}).locator('..').locator('p').first().innerText(), events.at(-1));
      const sha = process.argv[5];
      assert.ok(await page.getByText(sha, {exact:true}).isVisible());
      assert.equal(await page.locator('form').count(), 0);
      if (process.env.AEGIS_TEST_REACT) {
        const filter = page.getByRole('searchbox', {name:'Filter audit history'});
        await page.keyboard.press('Tab');
        assert.ok(await filter.evaluate(el => el===document.activeElement));
        const lastEvent = events.at(-1);
        await page.keyboard.type(lastEvent);
        assert.equal(await journal.locator('tbody tr:visible').count(), events.filter(e=>e===lastEvent).length);
        await page.keyboard.press('Tab');
        await page.keyboard.press('Enter');
        assert.equal(await journal.locator('tbody tr:visible').count(), events.length);
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
      return;
    }
    assert.match(await page.locator(':focus').innerText(), /^Incident /);
    await page.keyboard.press('Enter');
    await page.waitForURL('**/targets/*');
    assert.equal(await page.getByRole('heading', {name:'Investigation'}).count(), 1);
    assert.equal(await page.getByRole('heading', {name:'Incident timeline'}).count(), 1);
    assert.equal(await page.getByRole('table', {name:'Synthetic minute samples'}).count(), 1);
    assert.equal(await page.locator('form').count(), 0);
    const review = process.argv[3];
    if (review) {
      assert.ok(await page.getByText(/AWAITING_APPROVAL/).isVisible());
      await page.keyboard.press('Tab');
      await page.keyboard.press('Tab');
      await page.keyboard.press('Tab');
      assert.match(await page.locator(':focus').innerText(), /minute 5, generation 1/);
      await page.keyboard.press('Enter');
      assert.equal(await page.locator(':focus').getAttribute('id'), 'minute-1-5');
      const password = process.env.AEGIS_TEST_REVIEW_PASSWORD;
      const approver = await browser.newPage({
        httpCredentials: {username:'approver', password, origin:review},
        viewport: {width:390, height:844},
      });
      await approver.route('**/*', route => new URL(route.request().url()).origin === review
        ? route.continue() : route.abort());
      await approver.goto(review);
      assert.ok(await approver.getByRole('heading', {name:'Review proposal'}).isVisible());
      assert.ok(await approver.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
      await approver.keyboard.press('Tab');
      await approver.keyboard.press('Tab');
      assert.ok(await approver.getByLabel('Confirm your approver password').evaluate(el=>el===document.activeElement));
      await approver.keyboard.type(password);
      await approver.keyboard.press('Tab');
      assert.equal(await approver.locator(':focus').innerText(),'Decline');
      await approver.keyboard.press('Tab');
      assert.equal(await approver.locator(':focus').innerText(),'Approve');
      const response = approver.waitForResponse(r=>r.request().method()==='POST', {timeout:5000});
      await approver.keyboard.press('Enter');
      const posted = await response;
      assert.equal(posted.status(),200,posted.ok() ? undefined : await posted.text());
      await approver.getByRole('heading', {name:'Decision recorded'}).waitFor({timeout:5000});
      assert.equal(await approver.getByRole('status').innerText(),'QUEUED');
      await page.reload();
      assert.ok(await page.getByRole('heading', {name:/QUEUED/}).isVisible());
      return;
    }
    assert.ok(await page.getByRole('heading',{name:/RESOLVED/}).isVisible());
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
    if (process.env.AEGIS_TEST_REACT) {
      const filter = page.getByRole('searchbox', {name:'Filter audit history'});
      await filter.focus();
      await page.keyboard.type('TARGET_COMMIT');
      const rows = audit.locator('tbody tr:visible');
      assert.equal(await rows.count(), 1);
      assert.match(await rows.first().innerText(), /TARGET_COMMIT/);
      await page.keyboard.press('Tab');
      await page.keyboard.press('Enter');
      assert.ok(await rows.count() > 1);
    }
    await page.goBack();
    assert.ok(await page.getByRole('heading',{name:'Incidents',exact:true}).isVisible());
  } finally { await browser.close(); }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
