const byId = id => document.getElementById(id);
const put = (id, value) => { byId(id).textContent = value; };
const scenario = byId("scenario"), time = byId("time"), signal = byId("signal");
const services = ["checkout", "cart", "payments", "gateway"];
const filter = byId("filter"), theme = byId("theme");
for (const name of services) signal.add(new Option(name, name));
function selectDefault() {
  signal.value = scenario.value === "steady" ? "checkout" : scenario.value;
}
function applyTheme() {
  document.documentElement.dataset.theme = theme.value;
  try { localStorage.setItem("aegis-theme", theme.value); } catch { /* optional preference */ }
}
try {
  const saved = localStorage.getItem("aegis-theme");
  if (["auto","light","dark"].includes(saved)) theme.value = saved;
} catch { /* system theme */ }
applyTheme();
theme.onchange = applyTheme;

function restoreSelection() {
  const q = new URLSearchParams(location.search);
  const key = q.get("case"), step = q.get("step");
  scenario.value = Array.from(scenario.options).some(o=>o.value===key) ? key : "checkout";
  time.value = /^([1-9]|1[0-2])$/.test(step) ? step : "9";
  selectDefault();
  if (services.includes(q.get("service"))) signal.value = q.get("service");
  filter.value = q.get("filter")==="breach" ? "breach" : "all";
}
function remember(push) {
  const params = new URLSearchParams({case:scenario.value,step:time.value,service:signal.value,filter:filter.value});
  const next = "?"+params+location.hash;
  if (next!==location.search+location.hash) {
    history[push?"pushState":"replaceState"](null,"",next);
  }
}
let data, active;
function valid(d, key, step) {
  return d?.synthetic === true && d.inference === "disabled" && d.case === key &&
    d.step === step && d.limit === 200 && Array.isArray(d.alerts) && d.series && Object.keys(d.series).length === services.length &&
    Array.isArray(d.ranking) && d.ranking.length === services.length &&
    services.every(name => d.series[name].length === step &&
      d.series[name].every(row => row.length === 3 && row.every(Number.isFinite) &&
        row[0] >= 0 && row[0] <= 500 && Number.isSafeInteger(row[1]) && Number.isSafeInteger(row[2]) && row[1] >= 0 && row[1] <= row[2]) &&
      d.ranking.some(r => r.service === name && Number.isFinite(r.score) && r.score >= 0)) &&
    d.ranking.every((r,i)=>["requests","latency","error_rate"].includes(r.channel) &&
      (i===0 || r.score<=d.ranking[i-1].score)) &&
    d.alerts.every(a => services.includes(a.service) && Number.isInteger(a.minute) &&
      a.minute > 0 && a.minute <= step);
}

function row(parent, cells) {
  const tr = byId(parent).insertRow();
  for (const value of cells) tr.insertCell().textContent = value;
  return tr;
}

function draw() {
  if (!data || byId("results").hidden) return;
  const chart = byId("chart"), width = chart.clientWidth - 52;
  const samples = data.series[signal.value];
  const x = i => 36 + width*i/11, y = value => 190 - value*0.36;
  chart.replaceChildren();
  chart.setAttribute("aria-label", signal.value+" latency through minute "+samples.length+". Exact values under Detection evidence.");
  function shape(type, attributes, label="") {
    const el = document.createElementNS("http://www.w3.org/2000/svg",type);
    for (const [k,v] of Object.entries(attributes)) el.setAttribute(k,v);
    el.textContent = label;
    chart.append(el);
  }
  for (let tick=0; tick<=500; tick+=100) {
    const limit = tick === data.limit;
    shape("line",{x1:x(0), x2:x(11), y1:y(tick), y2:y(tick),
      stroke:limit?"var(--warn)":"var(--line)", "stroke-dasharray":limit?"5 4":"none"});
    shape("text",{x:2,y:y(tick)+4},tick);
  }
  for(let i=0;i<12;i++) shape("text",{x:x(i),y:212,"text-anchor":"middle"},i+1);
  const points = samples.map(([v],i)=>[x(i),y(v)].join(",")).join(" ");
  shape("polyline",{points,fill:"none",stroke:"var(--accent)","stroke-width":2.5,"stroke-linejoin":"round"});
  put("samples","");
  put("service",signal.value);
  samples.forEach(([ms,errors,requests],i)=>{
    shape("circle",{cx:x(i),cy:y(ms),r:i===samples.length-1?5:3,
      fill:ms>data.limit?"var(--warn)":"var(--accent)"});
    const title = document.createElementNS("http://www.w3.org/2000/svg","title");
    title.textContent = "Minute "+(i+1)+": "+ms+" ms";
    chart.lastElementChild.append(title);
    row("samples",[i+1,ms+" ms",errors,requests]);
  });
  const pointsList = chart.querySelectorAll("circle");
  let selected = -1;
  function inspect(i) {
    if (i===selected) return;
    pointsList[selected]?.removeAttribute("data-current");
    pointsList[i].setAttribute("data-current","");
    selected = i;
    const [ms, errors] = samples[i];
    put("inspect","Min "+(i+1)+" · "+ms+" ms · "+errors+" failed");
  }
  chart.onpointermove = e => {
    const i = Math.round((e.clientX-chart.getBoundingClientRect().left-36)*11/width);
    inspect(Math.min(samples.length-1,Math.max(0,i)));
  };
  chart.onpointerleave = ()=>inspect(samples.length-1);
  inspect(samples.length-1);
}

function renderServices() {
  put("rows","");
  if (!data) return;
  for (const {service} of data.ranking) {
    const [ms,errors,requests] = data.series[service].at(-1), high = ms > data.limit;
    if (!high && byId("filter").value === "breach") continue;
    const tr = row("rows",[service,ms+" ms",errors,requests,high?"Breaching":"Within limit"]);
    for (let i=1; i<=3; i++) {
      tr.cells[i].dataset.label = tr.closest("table").tHead.rows[0].cells[i].textContent;
    }
    tr.cells[4].className = high?"warn":"ok";
  }
  if (!byId("rows").rows.length) row("rows",["No services above the threshold."]).cells[0].colSpan=5;
}

function render() {
  byId("results").setAttribute("aria-busy","false");
  const current = services.map(s=>data.series[s].at(-1));
  const breaches = current.filter(r=>r[0]>data.limit).length;
  put("breaches",breaches+" / "+services.length);
  byId("breaches").className = breaches?"warn":"";
  put("peak",Math.max(...current.map(r=>r[0]))+" ms");
  put("errors",current.reduce((n,r)=>n+r[1],0));
  put("requests",current.reduce((n,r)=>n+r[2],0));
  put("limit",data.limit+" ms limit");
  put("rank","");
  for (const {service,score} of data.ranking) {
    const li = document.createElement("li"), meter = document.createElement("meter");
    meter.max = Math.max(1,data.ranking[0].score);
    meter.value = score;
    meter.setAttribute("aria-label",service+" relative deviation");
    const value = document.createElement("b");
    value.textContent = score.toFixed(2);
    li.append(service,meter,value);
    byId("rank").append(li);
  }
  put("diagnosis",breaches ? "Inspect "+data.ranking[0].service+" first. Cause unconfirmed. Model inference is off."
    : "No active latency breach. Model inference is off.");
  put("events",data.alerts.map(a=>a.service+" crossed the latency limit in minute "+a.minute+".").join(" ")
    || "No threshold crossings through minute "+data.step+".");
  put("state",breaches?"Degraded":"Within limit");
  byId("state").className = breaches?"warn":"ok";
  byId("results").hidden = false;
  renderServices();
  draw();
}

async function load() {
  active?.abort();
  const controller = new AbortController();
  active = controller;
  const key = scenario.value, step = Number(time.value);
  const params = new URLSearchParams({case:key,step:String(step)});
  time.setAttribute("aria-valuetext","Minute "+step+" of 12");
  put("clock","Minute "+String(step).padStart(2,"0")+" / 12");
  byId("prev").disabled = step===1;
  byId("next").disabled = step===12;
  byId("retry").hidden = true;
  byId("results").setAttribute("aria-busy","true");
  put("state","Loading replay…");
  byId("state").className = "";
  const timer = setTimeout(()=>controller.abort(),15000);
  let message = "Replay unavailable";
  try {
    const response = await fetch("/api/replay?"+params,{signal:controller.signal,cache:"no-store",redirect:"manual"});
    if ([401,403].includes(response.status)) message = "Sign in and reload";
    if (response.status===429) message = "Retry in one minute";
    if (response.redirected || response.type === "opaqueredirect") message = "Sign in and reload";
    if (!response.ok || response.redirected) throw Error();
    const result = await response.json();
    if (controller!==active) return;
    if (!valid(result,key,step)) throw Error();
    data = result;
    render();
  } catch {
    if (controller!==active) return;
    data = undefined;
    byId("results").hidden = true;
    byId("results").setAttribute("aria-busy","false");
    put("state",navigator.onLine?message:"Offline · reconnect to retry");
    byId("state").className = "warn";
    byId("retry").hidden = false;
  } finally { clearTimeout(timer); }
}
function change() {
  remember(true);
  return load();
}
byId("prev").onclick = ()=>{time.stepDown();change();};
byId("next").onclick = ()=>{time.stepUp();change();};
byId("retry").onclick = load;
time.onchange = change;
scenario.onchange = ()=>{selectDefault();change();};
signal.onchange = ()=>{remember(true);draw();};
filter.onchange = ()=>{remember(true);renderServices();};
new ResizeObserver(draw).observe(byId("chart"));
function mark() {
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash===(location.hash||"#overview")) link.setAttribute("aria-current","location");
    else link.removeAttribute("aria-current");
  }
}
function showSection() {
  mark();
  const section = location.hash.slice(1);
  if (["overview","services","evidence","main"].includes(section)) {
    byId(section).scrollIntoView();
  }
}

// The companion view uses only the API's bounded first-cut observations.
// Recorded cases never feed the synthetic time series or an online model.
function recordedView() {
  const incident = byId("incident"), report = byId("report"), query = byId("query");
  const body = byId("recordBody"), retry = byId("reloadRecord");
  const keys = [...incident.options].map(o => o.value);
  const references = ["E1","E2","E3","E4"];
  let packet;
  byId("synthetic").hidden = true;
  byId("recorded").hidden = false;
  document.title = "Rollout investigation · AEGIS";
  const navigation = byId("navigation");
  navigation.replaceChildren();
  for (const [name,href] of [["Decision","#investigation"],["Revisions","#revision"],["Evidence","#references"]]) {
    const a = document.createElement("a");
    a.href = href;
    a.textContent = name;
    navigation.append(a);
  }
  function filterEvidence() {
    const term = query.value.trim().toLowerCase();
    let visible = 0;
    for (const item of byId("citations").children) {
      item.hidden = !item.textContent.toLowerCase().includes(term);
      if (!item.hidden) visible++;
    }
    put("match",visible ? visible+" of 4 references" : "No matches. Try a service name or clear the search.");
  }
  function cite(id) {
    const a = document.createElement("a");
    a.href = "#"+id;
    a.className = "cite";
    a.textContent = id;
    return a;
  }
  function describe(id,text,refs) {
    byId(id).replaceChildren(text," ",...refs.map(cite));
  }
  function showAnchor() {
    for (const a of navigation.children) {
      if (a.hash === (location.hash || "#investigation")) a.setAttribute("aria-current","location");
      else a.removeAttribute("aria-current");
    }
    const id = location.hash.slice(1);
    if (references.includes(id) && packet) {
      query.value = "";
      filterEvidence();
      byId(id).focus();
    } else if (["revision","references","investigation","main"].includes(id)) {
      byId(id).scrollIntoView();
    }
  }
  function display(d) {
    put("recordState",d.source);
    put("classification",d.status);
    put("lead",d.headline);
    describe("support",d.support,["E2","E3","E4"]);
    describe("strength",d.strength,d.strength_refs);
    describe("against",d.against,["E1","E2"]);
    describe("action",d.next,["E1","E3"]);
    describe("shared",d.evidence.E3,["E3"]);
    const incomplete = d.sessions.length === 0;
    body.querySelector(".path").toggleAttribute("data-gap",incomplete);
    put("linkState",incomplete ? "Inventory comparison link unavailable at this cutoff." : "Observed call order in the controlled lab.");
    byId("cohorts").hidden = !d.sessions.length;
    put("historyRows","");
    for (const r of d.sessions) {
      row("historyRows",[r.session,r.v1.toFixed(2),r.v2.toFixed(2),(r.delta>0?"+":"")+r.delta.toFixed(2)]);
    }
    put("gap",incomplete ? d.evidence.E2 : "");
    put("questions","");
    put("response","");
    const field=byId("recordQuestion");
    field.value="";
    const normalize=text=>text.trim().toLowerCase().replace(/ +/g," ").replace(/\?$/,"");
    const choose=answer=>{
      for(const b of byId("questions").children) b.setAttribute("aria-pressed",String(b.textContent===answer?.question));
      if(answer) describe("response",answer.text,answer.refs);
      else put("response","Only the listed questions have verified evidence. Choose one to continue.");
    };
    field.oninput=()=>{
      for(const b of byId("questions").children) b.setAttribute("aria-pressed","false");
      put("response","");
    };
    byId("askRecord").onsubmit=event=>{
      event.preventDefault();
      choose(d.answers.find(a=>normalize(a.question)===normalize(field.value)));
    };
    for(const answer of d.answers) {
      const button = document.createElement("button");
      button.textContent = answer.question;
      button.setAttribute("aria-pressed","false");
      button.onclick = () => {
        field.value=answer.question;
        choose(answer);
      };
      byId("questions").append(button);
    }
    put("citations","");
    for (const id of references) {
      const line = document.createElement("li"), label = document.createElement("strong");
      line.id = id;
      line.tabIndex = -1;
      label.textContent = id;
      line.append(label,d.evidence[id]);
      byId("citations").append(line);
    }
    query.value = "";
    filterEvidence();
    body.hidden = false;
    report.disabled = false;
  }
  function validate(d,key) {
    const text = value => typeof value==="string" && value.length>0 && value.length<500;
    return d?.profile==="recorded-aggregates" && d.case===key &&
      [d.source,d.status,d.headline,d.support,d.against,d.next].every(text) &&
      Array.isArray(d.sessions) && d.sessions.length===(key==="C"?0:2) &&
      d.sessions.every((r,i)=>r.session===i+1 && [r.v1,r.v2,r.delta].every(Number.isFinite) &&
        r.v1>=0 && r.v2>=0 && Math.abs(r.v2-r.v1-r.delta)<0.005) &&
      references.every(id=>text(d.evidence?.[id])) &&
      text(d.strength) && Array.isArray(d.strength_refs) && d.strength_refs.length>0 &&
      d.strength_refs.every(ref=>references.includes(ref)) &&
      Array.isArray(d.answers) && d.answers.length===5 &&
      d.answers.every(a=>text(a.question) && text(a.text) && Array.isArray(a.refs) &&
        a.refs.length>0 && a.refs.every(ref=>references.includes(ref)));
  }
  async function read() {
    const key = new URLSearchParams(location.search).get("record");
    active?.abort();
    const controller = new AbortController();
    active = controller;
    packet = undefined;
    body.hidden = retry.hidden = report.disabled = true;
    incident.value = keys.includes(key) ? key : "";
    put("recordState","Reading recorded observations…");
    let failure = "Recording unavailable. Check the connection and retry.";
    const timer = setTimeout(()=>controller.abort(),15000);
    try {
      if (!keys.includes(key)) {
        failure = "Unknown recording. Choose an incident.";
        throw Error();
      }
      const response = await fetch("/api/replay?record="+key,{cache:"no-store",redirect:"manual",signal:controller.signal});
      if (response.status===429) failure = "Retry in one minute.";
      if ([401,403].includes(response.status) || response.redirected || response.type==="opaqueredirect") failure = "Sign in and reload.";
      if (!response.ok || response.redirected) throw Error();
      const result = await response.json();
      if (active!==controller) return;
      if (!validate(result,key)) throw Error();
      display(result);
      packet = result;
      showAnchor();
    } catch {
      if (active!==controller) return;
      body.hidden = report.disabled = true;
      retry.hidden = !keys.includes(key);
      put("recordState",navigator.onLine?failure:"Offline · reconnect to retry");
    } finally {clearTimeout(timer);}
  }
  incident.onchange = () => {
    history.pushState(null,"","?record="+incident.value);
    read();
  };
  query.oninput = filterEvidence;
  body.addEventListener("click", event=>{
    if (event.target.matches("a.cite")) {
      query.value = "";
      filterEvidence();
      if (location.hash===event.target.hash) showAnchor();
    }
  });
  retry.onclick = read;
  report.onclick = () => {
    const d = packet;
    if (!d) return;
    const lines = [
      "AEGIS · Recorded controlled traffic · "+incident.selectedOptions[0].textContent,
      d.source,"Fixed lab measurements. No live monitoring or operational authority.",
      "", "Observed evidence",...references.map(id=>id+" · "+d.evidence[id]),
      d.answers[0].text+" [E2]", "", "Assessment · "+d.status,d.headline,
      d.support+" [E2 E3 E4]",d.strength+" ["+d.strength_refs.join(" ")+"]",
      "", "Unresolved questions","Customer impact, root cause and recovery remain unverified. No action is authorized.", "", "Counterevidence and limits",d.against+" [E1 E2]",
      "", "Next diagnostic check",d.next+" [E1 E3]",
      "", "Source · research/experiments/controlled/RESULTS.md · first decisions only.",
    ];
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([lines.join("\n")+"\n"],{type:"text/plain;charset=utf-8"}));
    link.download = "aegis-recording-"+d.case+".txt";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  window.addEventListener("hashchange",showAnchor);
  window.addEventListener("popstate",()=>{
    if (packet && packet.case===new URLSearchParams(location.search).get("record")) showAnchor();
    else read();
  });
  window.addEventListener("offline",read);
  window.addEventListener("online",read);
  read();
}

if (new URLSearchParams(location.search).has("record")) {
  recordedView();
} else {
  window.addEventListener("hashchange",mark);
  window.addEventListener("popstate", async ()=>{
    restoreSelection();
    if (data?.case===scenario.value && data.step===Number(time.value)) {
      active?.abort();
      active = null;
      render();
    } else {
      await load();
    }
    showSection();
  });
  window.addEventListener("offline",load);
  window.addEventListener("online",load);
  restoreSelection();
  remember(false);
  mark();
  load().then(showSection);
}
