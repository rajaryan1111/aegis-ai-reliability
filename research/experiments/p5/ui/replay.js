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
