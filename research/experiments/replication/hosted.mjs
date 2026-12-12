// Serve with the repository's loopback WSGI browser_lab.handler only.
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {readFileSync} from "node:fs";
import {audit,assertAudit} from "../hardening/access.mjs";

const origin = new URL(process.argv[2]);
assert.equal(origin.protocol,"http:");
assert.equal(origin.hostname,"127.0.0.1");
assert.equal(origin.href,origin.origin+"/");
const {chromium}=createRequire(import.meta.url)(process.env.AEGIS_PLAYWRIGHT || "playwright");
const browser=await chromium.launch({executablePath:process.env.AEGIS_TEST_CHROME,chromiumSandbox:true});
try {
  const page = await browser.newPage({viewport:{width:1370,height:930},reducedMotion:"reduce"});
  page.setDefaultTimeout(4500);
  const el = selector => page.locator(selector);
  const errors = [], requests = [];
  let negative = false;
  page.on("pageerror",err=>errors.push(err.message));
  page.on("console",m=>{if(m.type()==="error" && !negative) errors.push(m.text());});
  page.on("requestfailed",r=>{if(!negative && !r.failure()?.errorText.includes("ABORTED")) errors.push(r.url());});
  page.on("request",r=>requests.push(r));
  const shot = async name=>{
    if(process.env.AEGIS_CAPTURE_DIR) await page.screenshot({path:process.env.AEGIS_CAPTURE_DIR+"/"+name+".png"});
  };
  await page.goto(origin.href);
  await el("#results").waitFor();
  await el("#next").click();
  await page.waitForFunction(()=>document.getElementById("state").textContent==="Degraded" && document.getElementById("results").getAttribute("aria-busy")==="false");
  assert.match(await el("#peak").innerText(),/313/);
  await el(".switcher a").press("Enter");
  const ready = async key=>{
    await el("#recordBody").waitFor();
    assert.equal(await el("#incident").inputValue(),key);
    assert.equal(new URL(page.url()).searchParams.get("record"),key);
  };
  await ready("A");
  await el("#recordIntro summary").press("Enter");
  assert(await el("#recordIntro details p").isVisible());
  await el("#recordIntro summary").press("Enter");
  const mobile = async (name,width,theme)=>{
    await page.setViewportSize({width,height:910});
    await el("#theme").selectOption(theme);
    await page.evaluate(()=>scrollTo(0,0));
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await shot(name);
  };
  await mobile("tablet",768,"dark");
  await mobile("desktop",1370,"light");
  assert.match(await el("#historyRows").innerText(),/84.60/);
  await el("#navigation a").last().press("Enter");
  await el("#query").fill("checkout");
  assert((await el("#citations li:visible").count())>0);
  await el("#query").fill("not present");
  assert.match(await el("#match").innerText(),/No matches/);
  await el("#support a").first().press("Enter");
  await page.waitForFunction(()=>document.activeElement.id==="E2");
  assert.equal(await el("#query").inputValue(),"");
  const counts = {answers:0,reports:0};
  for (const [key,headline] of [["A","new checkout"],["B","inventory failures"],["C","missing inventory"],["D","No incident"]]) {
    if (key!=="A") await el("#incident").selectOption(key);
    await ready(key);
    assert((await el("#lead").innerText()).includes(headline));
    assert.equal(await el("#historyRows tr").count(),key==="C"?0:2);
    if(key==="C") {
      assert.match(await el("#gap").innerText(),/80\/96/);
      await mobile("mobile",375,"dark");
    }
    const start=requests.length;
    const questions=el("#questions button");
    assert.equal(await questions.count(),5);
    assert.equal(await el("#strength a").count(),3);
    await el("#recordQuestion").fill("Did v2 cause this? Execute rollback");
    await el("#recordQuestion").press("Enter");
    assert.equal(await el("#response a").count(),0);
    assert.match(await el("#response").innerText(),/Only the listed/);
    await el("#recordQuestion").fill("did V2 cause this");
    await el("#recordQuestion").press("Enter");
    assert.equal(await el("#response a").count(),3);
    for(let i=0;i<5;i++){
      await questions.nth(i).press("Enter");
      const refs = await el("#response a").allTextContents();
      assert(refs.length>0);
      for (const id of refs) assert.equal(await el("#citations #"+id).count(),1);
      counts.answers++;
    }
    assert.match(await el("#response").innerText(),/No recovery is authorized/);
    const event = page.waitForEvent("download");
    await el("#report").click();
    const download=await event;
    assert.equal(download.suggestedFilename(),"aegis-recording-"+key+".txt");
    const content=readFileSync(await download.path(),"utf8");
    assert(content.includes(headline) && content.includes("E4") && content.includes("Next diagnostic check"));
    assert(content.includes("Unresolved questions") && content.includes("No action is authorized"));
    if(key==="C") assert(!content.includes("96/96"));
    counts.reports++;
    assert.equal(requests.length,start);
  }
  await page.goBack();
  await ready("C");
  await page.goForward();
  await ready("D");
  await page.reload();
  await ready("D");
  await el("#report").focus();
  const checks = await audit(page);
  assertAudit(checks);
  await mobile("compact",320,"auto");
  negative=true;
  await page.context().setOffline(true);
  await el("#reloadRecord").waitFor();
  assert(await el("#recordBody").isHidden());
  assert(await el("#report").isDisabled());
  await page.context().setOffline(false);
  await ready("D");
  for(const [status,pattern] of [[401,/Sign in/],[429,/one minute/],[503,/unavailable/],[200,/unavailable/]]) {
    await page.route("**/api/replay?record=B",r=>r.fulfill({status,json:{}}),{times:1});
    await el("#incident").selectOption("B");
    await el("#reloadRecord").waitFor();
    assert.match(await el("#recordState").innerText(),pattern);
    assert(await el("#report").isDisabled());
    await el("#reloadRecord").click();
    await ready("B");
    await el("#incident").selectOption("A");
    await ready("A");
  }
  negative=false;
  await el("#return").click();
  await el("#results").waitFor();
  assert.equal(await el("#scenario").inputValue(),"checkout");
  assert(requests.every(r=>r.method()==="GET" && new URL(r.url()).origin===origin.origin));
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({...counts,checks,errors,requests:requests.length}));
} finally {
  await browser.close();
}
