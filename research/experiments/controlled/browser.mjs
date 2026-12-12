// Exercise the private viewer against a completed, local A–D capture. No saved profile.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createRequire} from "node:module";
import {audit, assertAudit} from "../hardening/access.mjs";

export async function verifyLive(page, origin, code) {
  assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
  assert(code.length > 0);
  let errors = 0, fail = false;
  page.on("pageerror", () => errors++);
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (fail && url.pathname === "/packets") return route.fulfill({status:503, body:""});
    return route.continue();
  });
  await page.goto(origin);
  const login = async value => {
    try {
      await page.getByLabel("Local access code").fill(value);
    } catch {
      throw Error("Could not fill local access form");
    }
    await page.keyboard.press("Enter");
  };
  const hidden = async () => {
    await page.locator("#error").waitFor({state:"visible"});
    assert(!await page.locator("#results").isVisible());
    assert.equal(await page.locator("#summary").textContent(), "");
  };
  assert(!await page.locator("#actions").isVisible());
  await login("invalid-code");
  await hidden();
  await login(code);
  const ready = () => page.locator("#results").waitFor({state:"visible"});
  await ready();
  assert.equal(await page.locator("#code").inputValue(), "");
  assert(!page.url().includes(code));
  assert(!await page.evaluate(value => [localStorage,sessionStorage].some(
    storage => JSON.stringify(storage).includes(value)), code));
  assert.match(await page.locator("#mode").innerText(), /recorded/i);
  const list = page.locator("#cases");
  const ids = await list.locator("option").evaluateAll(opts => opts.map(o => o.value).filter(Boolean));
  assert(ids.length >= 4);
  const outcomes = new Set();
  for (const id of ids) {
    await list.selectOption(id);
    const outcome = await page.locator("#results").getAttribute("data-outcome");
    outcomes.add(outcome);
    assert.equal(await page.locator("#health tr").count(), 3);
    assert(await page.locator("#timeline li").count() > 0);
    assert(await page.locator("#summary").innerText());
    assert(await page.locator("#confidence").innerText());
    assert(await page.locator("#next").innerText());
    assert.equal(await page.locator("#ranking details").count() === 0, outcome === "healthy");
    const refs = page.locator("#results a[href^='#ref-']");
    assert(await refs.count() > 0);
    assert(await refs.evaluateAll(links => links.every(a => document.querySelector(a.hash))));
    if (outcome === "release" || outcome === "dependency") {
      assert.equal(await page.locator("#revisions tr").count(), 2);
      assert(await page.locator("#ranking details:first-child .against").innerText());
    }
    if (outcome === "abstain") assert(await page.locator("#missing li").count() > 0);
    if (outcome === "release") {
      const link = refs.first();
      await link.focus();
      await page.keyboard.press("Enter");
      assert(await page.locator("#sources").evaluate(d => d.open));
      assert(await page.evaluate(() => document.activeElement.id.startsWith("ref-")));
      const pending = page.waitForEvent("download");
      await page.getByRole("button",{name:"Export text"}).click();
      const download = await pending;
      const report = readFileSync(await download.path(),"utf8");
      assert(report.includes(id) && report.includes(await page.locator("#summary").innerText()));
      assert(report.includes("Counterevidence") && /[a-f0-9]{64}/.test(report) && !report.includes(code));
      await download.delete();
    }
  }
  for (const required of ["release","dependency","abstain","healthy"]) assert(outcomes.has(required));
  await list.selectOption(ids[0]);
  await page.locator("#refresh").click();
  await page.waitForFunction(() => !document.getElementById("refresh").disabled);
  await page.locator("#forward").focus();
  await page.keyboard.press("Enter");
  assert.equal(await list.inputValue(),ids[1]);
  await page.locator("#refresh").click();
  await page.waitForFunction(() => !document.getElementById("refresh").disabled);
  await page.locator("#back").click();
  assert.equal(await list.inputValue(),ids[0]);
  await page.locator("#sources").evaluate(d => { d.open = true; });
  const checks = await audit(page);
  assertAudit(checks);
  await page.setViewportSize({width:320,height:740});
  assert(!await page.evaluate(() => document.documentElement.scrollWidth > innerWidth));
  fail = true;
  await page.locator("#refresh").click();
  await hidden();
  fail = false;
  await page.locator("#refresh").click();
  await ready();
  assert.equal(await list.inputValue(),ids[0]);
  await page.locator("#lock").click();
  assert(!await page.locator("#actions").isVisible());
  assert(!await page.locator("#results").isVisible());
  assert.equal(await page.locator("#summary").textContent(), "");
  assert.equal(errors,0);
  return {packets:ids.length, outcomes:[...outcomes], checks, errors};
}

if (import.meta.main) {
  // Keep the temporary viewer code off the command line and out of diagnostics.
  const {chromium} = createRequire(import.meta.url)(process.env.AEGIS_PLAYWRIGHT || "playwright");
  const browser = await chromium.launch({executablePath:process.env.AEGIS_TEST_CHROME, chromiumSandbox:true});
  try {
    const page = await browser.newPage({reducedMotion:"reduce"});
    page.setDefaultTimeout(5000);
    console.log(JSON.stringify(await verifyLive(page,process.argv[2],readFileSync(0,"utf8").trim())));
  } finally {
    await browser.close();
  }
}
