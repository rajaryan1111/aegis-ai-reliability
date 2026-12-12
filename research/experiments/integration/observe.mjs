// Keep the real browser and authenticated viewer in the measurement interval.
import {createRequire} from "node:module";
import {readFileSync} from "node:fs";
import assert from "node:assert/strict";

const origin=process.argv[2];
assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
const {chromium}=createRequire(import.meta.url)(process.env.AEGIS_PLAYWRIGHT || "playwright");
const browser=await chromium.launch({executablePath:process.env.AEGIS_TEST_CHROME,chromiumSandbox:true});
try {
  const page=await browser.newPage({reducedMotion:"reduce"});
  await page.route("**/*",route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
  await page.goto(origin);
  await page.getByLabel("Local access code").fill(readFileSync(0,"utf8").trim());
  await page.keyboard.press("Enter");
  await page.getByText("Live collection",{exact:true}).waitFor({state:"visible"});
  console.log("ready");
  await page.locator("#results").waitFor({state:"visible",timeout:60000});
  assert.equal(await page.locator("#mode").innerText(),"Live collection");
  await page.getByText("Recorded replay",{exact:true}).waitFor({state:"visible",timeout:180000});
  assert.equal(await page.locator("#cases option").count(),13);
  console.log("recorded");
} finally { await browser.close(); }
