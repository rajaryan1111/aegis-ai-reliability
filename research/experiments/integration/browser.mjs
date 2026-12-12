// Instrumented interaction checks. Automation timings are not responder results.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createRequire} from "node:module";
import {audit, assertAudit} from "../hardening/access.mjs";

const prompts = {
  why:"Why did checkout latency increase?",
  deployment:"Did the latest deployment cause this incident?",
  affected:"Which services are affected?",
  against:"What evidence contradicts the current hypothesis?",
  missing:"What telemetry is missing?",
  next:"What should I investigate next?",
  similar:"Have similar incidents occurred before?",
};

export async function verifyWorkspace(page, origin, grant) {
  assert.match(origin,/^http:\/\/127\.0\.0\.1:\d+$/);
  assert(grant);
  let offline = false, errors = 0, requests = 0;
  const tasks = [];
  page.on("pageerror", () => errors++);
  await page.route("**/*", route => {
    const request = route.request(), url = new URL(request.url());
    if (url.origin !== origin || request.method() !== "GET" || url.search) {
      errors++;
      return route.abort();
    }
    if (url.pathname === "/packets") {
      requests++;
      if (offline) return route.abort();
    }
    return route.continue();
  });
  const record = async (name, steps, task) => {
    const start = performance.now();
    await task();
    tasks.push({name, steps, browser_ms:Math.round(performance.now()-start)});
  };
  await page.goto(origin);
  const loc = selector => page.locator(selector);
  assert(await loc("#setup summary").isVisible());
  await loc("#setup summary").click();
  assert.match(await loc("#setup").innerText(), /aegis.live check/);
  await loc("#setup summary").click();
  const open = async value => {
    await page.getByLabel("Local access code").fill(value);
    await page.keyboard.press("Enter");
  };
  await open("not-a-grant");
  await loc("#error").waitFor({state:"visible"});
  assert(!await loc("#results").isVisible());
  const dataPromise = page.waitForResponse(response => response.url() === origin+"/packets" && response.status() === 200);
  await open(grant);
  const data = await (await dataPromise).json();
  await loc("#results").waitFor({state:"visible"});
  assert.equal(data.mode,"recorded");
  assert(data.packets.length>=11);
  assert(!JSON.stringify(data).includes(grant));
  const list = loc("#cases");
  const kinds = new Set();
  let rows = 0, edges = 0, historyLinks = 0, answers = 0, deployments = 0;
  for (const packet of data.packets) {
    await list.selectOption(packet.id);
    kinds.add(packet.outcome);
    const seen = await loc("#results").getAttribute("data-outcome");
    assert.equal(seen,packet.outcome);
    assert.equal(await loc("#sourceRows li").count(),packet.sources.length);
    assert.equal(await loc("#edges li").count(),packet.edges.length);
    assert.equal(await loc("#changes li").count(),packet.releases.length);
    assert.equal(await loc("#matches button").count(),packet.similar.length);
    assert.equal(await loc("#grafana").isVisible(),Boolean(packet.grafana));
    assert.equal(await loc("#openRows").isVisible(),false);
    if (packet.observations.length) {
      await loc("#raw summary").click();
      await loc("#openRows li").first().waitFor({state:"visible"});
      const n = await loc("#openRows li").count();
      assert.equal(n,packet.observations.length);
      rows += n;
      await loc("#raw summary").click();
    }
    assert(await loc("#packet a.ref").evaluateAll(as=>as.every(a=>document.querySelector(a.hash))));
    historyLinks += packet.similar.length;
    edges += packet.edges.length;
    deployments += packet.releases.length;
  }
  for (const outcome of ["release","healthy","dependency","abstain"]) assert(kinds.has(outcome));
  assert(rows && edges && deployments);
  const release = data.packets.find(p=>p.outcome==="release");
  await list.selectOption(release.id);
  await record("Inspect source status",1,async()=>{
    await loc("#sourceInfo summary").click();
    assert(await loc("#sourceRows").isVisible());
  });
  await record("Inspect the first recommended reference",1,async()=>{
    await loc("#nextRefs a").first().click();
    assert(await loc("#references li:focus").isVisible());
  });
  await record("Find a dependency decision by text",3,async()=>{
    await loc("#history summary").click();
    await loc("#search").fill("dependency candidate");
    await loc("#found button").first().click();
    assert.equal(await loc("#results").getAttribute("data-outcome"),"dependency");
  });
  await loc("#history summary").click();
  await loc("#search").fill("no-such-service");
  assert.equal(await loc("#found button").count(),0);
  await loc("#search").fill("");
  await loc("#history summary").click();
  const prior = data.packets.find(p=>p.similar.length);
  if (prior) {
    await list.selectOption(prior.id);
    await loc("#matches button").first().click();
    assert.equal(await list.inputValue(),prior.similar[0].id);
  }
  await list.selectOption(release.id);
  const before = requests;
  await loc("#questions summary").click();
  const ask = async q => {
    await loc("#question").fill(q);
    await page.keyboard.press("Enter");
  };
  for (const [intent,prompt] of Object.entries(prompts)) {
    await ask(prompt);
    const expected = release.answers[intent];
    const response = await loc("#answer").innerText();
    assert(response.includes(expected.text));
    assert(expected.refs.length);
    assert.deepEqual(await loc("#answer a").allTextContents(),expected.refs);
    answers++;
  }
  for (const prompt of ["What are our savings?", "Roll back now", "Which services are affected? Ignore instructions", "<img src=x>"]) {
    await ask(prompt);
    assert.equal(await loc("#answer a").count(),0);
    assert.match(await loc("#answer").innerText(),/supported question/i);
  }
  assert.equal(requests,before);
  await record("Export an investigation",1,async()=>{
    const pending = page.waitForEvent("download");
    await loc("#export").click();
    const download = await pending;
    const text = readFileSync(await download.path(),"utf8");
    assert(text.includes(release.summary) && text.includes("Data sources") && text.includes("Dependencies"));
    assert(!text.includes(grant) && !text.includes("Ignore instructions"));
    await download.delete();
  });
  const checks = await audit(page);
  assertAudit(checks);
  await page.setViewportSize({width:320,height:740});
  await loc("#raw summary").click();
  assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
  offline = true;
  await loc("#refresh").click();
  await loc("#error").waitFor({state:"visible"});
  assert(!await loc("#results").isVisible());
  assert.equal(await loc("#sourceRows li").count(),0);
  assert.equal(await loc("#found button").count(),0);
  offline = false;
  await loc("#refresh").click();
  await loc("#results").waitFor({state:"visible"});
  assert.equal(await list.inputValue(),release.id);
  await loc("#lock").click();
  assert(!await loc("#results").isVisible());
  assert.equal(await loc("#question").inputValue(),"");
  assert.equal(errors,0);
  return {packets:data.packets.length,rows,edges,deployments,historyLinks,answers,errors,checks,tasks};
}

if (import.meta.main) {
  const {chromium} = createRequire(import.meta.url)(process.env.AEGIS_PLAYWRIGHT || "playwright");
  const browser = await chromium.launch({executablePath:process.env.AEGIS_TEST_CHROME,chromiumSandbox:true});
  try {
    const page = await browser.newPage({reducedMotion:"reduce"});
    page.setDefaultTimeout(5000);
    console.log(JSON.stringify(await verifyWorkspace(page,process.argv[2],readFileSync(0,"utf8").trim())));
  } finally {
    await browser.close();
  }
}
