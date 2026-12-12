// Exercise the real JS against all 36 WSGI envelopes on an isolated test origin.
export async function verifyReplay(page, fixture, profileOnly = false) {
  const origin = "https://aegis-replay.test";
  let fault = 0;
  const errors = [];
  page.on("pageerror", error => errors.push(error.name));
  const check = (ok, name) => { if (!ok) throw Error(name); };
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (url.pathname === "/api/replay") {
      if (fault === 503 || fault === 403 || fault === 429) return route.fulfill({status:fault,body:""});
      const item = fixture.cases[url.searchParams.get("case")][Number(url.searchParams.get("step"))-1];
      if (fault === 1) return route.fulfill({json:{...item,ranking:[]}});
      return route.fulfill({json:item});
    }
    const name = url.pathname.slice(1) || "index.html";
    const mime = {"index.html":"text/html","console.css":"text/css","replay.js":"text/javascript"};
    if (!Object.hasOwn(mime,name)) return route.abort();
    return route.fulfill({contentType:mime[name]+"; charset=utf-8",body:fixture.assets[name]});
  });
  await page.setViewportSize({width:1280,height:900});
  await page.emulateMedia({colorScheme:"light",reducedMotion:"reduce"});
  const ready = () => page.locator("#results").waitFor({state:"visible",timeout:4000});
  const stats = [];
  for (let i=0; i<3; i++) {
    await page.goto(origin+"/?case=checkout&step=9");
    await ready();
    stats.push(await page.evaluate(async () => {
      let paint = null, shift = 0;
      const l = new PerformanceObserver(list=>{paint=list.getEntries().at(-1).startTime;});
      const c = new PerformanceObserver(list=>{
        for (const x of list.getEntries()) if (!x.hadRecentInput) shift+=x.value;
      });
      l.observe({type:"largest-contentful-paint",buffered:true});
      c.observe({type:"layout-shift",buffered:true});
      await new Promise(resolve=>setTimeout(resolve,500));
      l.disconnect();
      c.disconnect();
      return [paint,shift];
    }));
  }
  if (profileOnly) return {stats};
  let count = 0;
  for (const [key,items] of Object.entries(fixture.cases)) {
    await page.selectOption("#scenario",key);
    await ready();
    for (const d of items) {
      await page.locator("#time").fill(String(d.step));
      await ready();
      const shown = await page.evaluate(() => {
        const get = id => document.getElementById(id);
        return {
          peak:get("peak").textContent, count:get("requests").textContent,
          errors:get("errors").textContent, events:get("events").textContent,
          rank:Array.from(get("rank").children, e=>[e.firstChild.textContent,e.lastChild.textContent]),
          rows:Array.from(get("rows").rows,r=>Array.from(r.cells,c=>c.textContent)),
          points:get("chart").querySelectorAll("circle").length,
          samples:get("samples").rows.length,
        };
      });
      const current = Object.values(d.series).map(x=>x.at(-1));
      check(shown.peak===Math.max(...current.map(x=>x[0]))+" ms", "peak");
      check(+shown.count===current.reduce((a,x)=>a+x[2],0), "requests");
      check(+shown.errors===current.reduce((a,x)=>a+x[1],0), "errors");
      check(shown.points===d.step && shown.samples===d.step,"chart coverage");
      check(shown.rank.length===4 && shown.rows.length===4,"services");
      for (const [i,r] of d.ranking.entries()) {
        const [ms,errors,requests] = d.series[r.service].at(-1);
        check(shown.rank[i][0]===r.service && shown.rank[i][1]===r.score.toFixed(2),"ranking");
        check(shown.rows[i].join("|")===[r.service,ms+" ms",errors,requests,ms>d.limit?"Breaching":"Within limit"].join("|"),"health");
      }
      check(d.alerts.length ? d.alerts.every(a=>shown.events.includes(a.service+" crossed the latency limit in minute "+a.minute+".")) : shown.events.includes("No threshold"),"history");
      count++;
    }
  }
  for (const [code,message] of [[403,"Sign in"],[429,"Retry in"],[503,"unavailable"],[1,"unavailable"]]) {
    fault = code;
    await page.click("#prev");
    await page.locator("#retry").waitFor({timeout:3500});
    check(await page.locator("#results").isHidden(),"stale data");
    check((await page.innerText("#state")).includes(message),"error message");
    fault = 0;
    await page.click("#retry");
    await ready();
  }
  await page.selectOption("#signal","gateway");
  await page.selectOption("#filter","breach");
  await page.goBack();
  check(await page.inputValue("#filter")==="all","history back");
  await page.goForward();
  check(await page.inputValue("#filter")==="breach","history forward");
  await page.reload();
  await ready();
  check(await page.inputValue("#signal")==="gateway","reload selection");
  check((await page.innerText("#rows")).includes("No services"),"empty");
  check(errors.length===0,"page error");
  return {stats,count,failuresExercised:4};
}
