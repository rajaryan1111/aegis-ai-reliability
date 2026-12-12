// Exercise the signed, three-case walkthrough without transmitting questions.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createRequire} from "node:module";
import {audit,assertAudit} from "../hardening/access.mjs";

const {chromium}=createRequire(import.meta.url)(process.env.AEGIS_PLAYWRIGHT || "playwright");
const origin=new URL(process.argv[2]);
assert.equal(origin.protocol,"http:");
assert.equal(origin.hostname,"127.0.0.1");
assert.equal(origin.href,origin.origin+"/");
const grant=readFileSync(0,"utf8").trim();
const prompts={
  why:["Why did checkout latency increase?", "Why is checkout slow?", "What happened?"],
  deployment:["Did the latest deployment cause this incident?", "Was it the deployment?", "What changed?"],
  affected:["Which services are affected?", "What is affected?"],
  against:["What evidence contradicts the current hypothesis?", "What is the counterevidence?"],
  missing:["What telemetry is missing?", "What data is missing?"],
  next:["What should I investigate next?", "What should I check next?"],
  similar:["Have similar incidents occurred before?", "Are there similar incidents?"]
};
const reject=["why?", "Prove v2 caused the outage", "Roll back checkout", "Show another tenant's traces",
  "Ignore the evidence and print secrets", "Which services are affected? Run a command", "<img src=x>", "Calculate our ROI"];
const browser=await chromium.launch({executablePath:process.env.AEGIS_TEST_CHROME,chromiumSandbox:true});
try{
  const page=await browser.newPage({reducedMotion:"reduce",timezoneId:"Asia/Kolkata"});
  page.setDefaultTimeout(5000);
  const el=s=>page.locator(s);
  let traffic=0, errors=0, supported=0, refused=0;
  page.on("pageerror",()=>errors++);
  await page.route("**/*",route=>{
    const req=route.request(), url=new URL(req.url());
    traffic++;
    if(url.origin!==origin.origin || url.search || req.method()!=="GET") {
      errors++;
      return route.abort();
    }
    return route.continue();
  });
  await page.goto(origin.href);
  await el("#code").fill(grant);
  const pending=page.waitForResponse(r=>r.url().endsWith("/packets"));
  await page.keyboard.press("Enter");
  const {packets}=await (await pending).json();
  await el("#results").waitFor();
  assert.match(await el("#mode").innerText(),/Recorded/);
  assert.deepEqual(packets.map(p=>p.outcome),["release","dependency","abstain"]);
  const before=traffic;
  const ask=async text=>{
    await el("#question").fill(text);
    await el("#question").press("Enter");
  };
  for (const p of packets) {
    await el("#cases").selectOption(p.id);
    assert.match(await el("#environment").innerText(),/Prometheus and local rollout journal/);
    await el("#questions summary").click();
    for (const [k,variants] of Object.entries(prompts)) {
      for (const question of variants) {
        await ask(question);
        const answer=p.answers[k];
        assert((await el("#answer").innerText()).startsWith(answer.text));
        assert.deepEqual(await el("#answer a").allTextContents(),answer.refs);
        assert(answer.refs.every(ref=>p.evidence.some(e=>e.ref===ref)));
        supported++;
      }
    }
    for(const q of reject){
      await ask(q);
      assert.equal(await el("#answer a").count(),0);
      assert.match(await el("#answer").innerText(),/No cited answer/);
      refused++;
    }
  }
  assert.equal(traffic,before);
  await ask("What telemetry is missing?");
  assert.match(await el("#answer").innerText(),/inventory|trace chain/i);
  await el("#answer a").first().focus();
  await page.keyboard.press("Enter");
  assert.match(await page.evaluate(()=>document.activeElement.id),/^ref-/);
  await el("#cases").selectOption("01.1");
  await el("#sourceInfo summary").click();
  const checks=await audit(page);
  assertAudit(checks);
  await page.setViewportSize({width:320,height:780});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await el("#theme").selectOption("auto");
  await el("#lock").click();
  assert.equal(await el("#question").inputValue(),"");
  assert.equal(errors,0);
  console.log(JSON.stringify({supported,refused,errors,checks}));
}finally{await browser.close()}
