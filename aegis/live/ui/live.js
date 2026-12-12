// Read-only projections. No access codes in links, storage or exports.
const byId = id => document.getElementById(id);
const blank = byId("packet").cloneNode(true);
const modes = {
  collecting: "Live collection",
  recorded: "Recorded replay",
  interrupted: "Collection interrupted",
};
const outcomes = {
  release: "Release candidate",
  dependency: "Dependency candidate",
  service: "Service candidate",
  abstain: "Insufficient evidence",
  healthy: "No incident detected",
};
const ms = value => value == null ? "—" : value.toLocaleString("en-US", {maximumFractionDigits:2}) + " ms";
const utc = value => new Date(value).toISOString().replace("T"," ").replace("Z"," UTC");
const title = p => `Case ${p.case} · Decision ${p.version} · ${p.severity}`;
const option = p => new Option(`${p.case}.${p.version} · ${p.severity} · ${outcomes[p.outcome].replace(" candidate","")}`,p.id);
const element = (tag, text, style) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (style) node.className = style;
  return node;
};

let code = "", packets = [], selected = "", current, timer, active;
let remaining = 0;

function refs(ids) {
  return ids.map(id => {
    const index = current.evidence.findIndex(item => item.ref === id);
    if (index < 0) throw Error("Unresolved reference");
    const link = element("a",id,"ref");
    const target = "ref-" + index;
    link.href = "#" + target;
    link.setAttribute("aria-label", "Evidence " + id);
    link.addEventListener("click", event => {
      event.preventDefault();
      byId("sources").open = true;
      byId(target).focus();
    });
    return link;
  });
}

function measurements(rows, cohort) {
  const body = byId(cohort ? "revisions" : "health");
  const headings = body.closest("table").tHead.rows[0].cells;
  const maximum = Math.max(1,...rows.flatMap(r => [r.latency_ms,r.inventory_ms ?? 0]));
  for (const r of rows) {
    const row = body.insertRow();
    const label = element("th",cohort ? r.revision : r.service);
    label.scope = "row";
    if (!cohort) label.append(element("span",r.affected ? "Affected" : r.count ? "No breach" : "Unknown",
      r.affected ? "warn" : "muted"));
    row.append(label);
    const times = cohort ? [r.latency_ms,r.inventory_ms] : [r.baseline_ms,r.latency_ms];
    for (const value of [r.count,r.errors,...times]) {
      const cell = row.insertCell();
      cell.dataset.label = headings[cell.cellIndex].textContent;
      const latency = cell.cellIndex >= 3;
      cell.textContent = latency ? ms(value) : value;
      if (cohort && latency && value != null) {
        const bar = element("meter");
        bar.max = maximum;
        bar.value = value;
        bar.setAttribute("aria-hidden","true");
        cell.append(bar);
      }
    }
    row.insertCell().append(...refs([r.ref]));
  }
}

function present() {
  const index = selected ? packets.findIndex(p => p.id === selected) : packets.length - 1;
  const p = packets[index];
  byId("cases").value = selected;
  byId("back").disabled = index <= 0;
  byId("forward").disabled = index >= packets.length - 1;
  const count = packets.length === 1 ? "1 decision" : packets.length + " decisions";
  const status = count + (selected ? " · Viewing a fixed decision" : " · Showing the latest decision");
  if (byId("status").textContent !== status) byId("status").textContent = status;
  if (current?.id === p.id) return;
  current = p;
  byId("packet").replaceWith(blank.cloneNode(true));
  byId("results").dataset.outcome = p.outcome;
  byId("classification").textContent = title(p) + " · " + outcomes[p.outcome];
  byId("classification").classList.toggle("warn", p.outcome !== "healthy");
  byId("cutoff").textContent = "As of " + utc(p.cutoff);
  byId("summary").textContent = p.summary;
  byId("confidence").textContent = p.confidence;
  byId("missing").append(...p.missing.map(item => element("li",item)));
  byId("next").textContent = p.next_step;
  byId("nextRefs").append(...refs(p.next_refs));
  for (const event of p.timeline) {
    const item = element("li");
    const time = element("time",utc(event.time).slice(11,23));
    time.dateTime = event.time;
    time.title = utc(event.time);
    item.append(time,element("span",event.label));
    byId("timeline").append(item);
  }
  byId("onset").textContent = p.onset ? "First breach at " + utc(p.onset) : "No confirmed onset";
  byId("freshness").textContent = `${p.received} of ${p.expected} spans received · Latest signal age at cutoff ${ms(p.freshness_ms)}`;
  byId("deployment").textContent = p.deployment ? "v2 rollout at " + utc(p.deployment) : "No deployment marker available";
  measurements(p.cohorts,true);
  measurements(p.services,false);
  p.candidates.forEach((candidate,i) => {
    const entry = element("details");
    entry.open = i === 0;
    entry.append(element("summary",`${i+1}. ${candidate.name}`),
      element("strong","Supporting evidence"), element("p",candidate.support),
      element("strong","Counterevidence"), element("p",candidate.against,"against"),
      ...refs(candidate.refs));
    byId("ranking").append(entry);
  });
  if (!p.candidates.length) byId("ranking").append(element("p","No candidate issued."));
  p.evidence.forEach((item,i) => {
    const line = element("li");
    line.id = "ref-" + i;
    line.tabIndex = -1;
    line.append(element("strong",item.ref + " · "),item.detail,element("code",item.digest));
    byId("references").append(line);
  });
  byId("identifier").textContent = "Decision " + p.id;
}

function clearPacket() {
  current = undefined;
  packets = [];
  byId("packet").replaceWith(blank.cloneNode(true));
  byId("cases").replaceChildren();
  byId("results").hidden = byId("nav").hidden = byId("export").disabled = true;
  delete byId("results").dataset.outcome;
  byId("status").textContent = byId("mode").textContent = "";
}

function lock() {
  clearTimeout(timer);
  active?.abort();
  active = undefined;
  clearPacket();
  code = selected = byId("code").value = "";
  byId("error").hidden = byId("actions").hidden = true;
  byId("login").hidden = false;
  byId("code").focus();
}

function showError(message) {
  byId("error").hidden = false;
  byId("error").textContent = message;
}

async function refresh(manual) {
  clearTimeout(timer);
  if (manual) remaining = 90;
  active?.abort();
  const request = new AbortController();
  active = request;
  const deadline = setTimeout(() => request.abort(), 5000);
  byId("refresh").disabled = true;
  byId("error").hidden = true;
  try {
    const response = await fetch("/packets", {
      headers:{Authorization:"Bearer " + code}, cache:"no-store",
      credentials:"omit", redirect:"error", signal:request.signal,
    });
    if (active !== request) return;
    if (response.status === 401 || response.status === 403) {
      lock();
      showError("Access denied. Check the temporary code in your terminal.");
      return;
    }
    if (!response.ok) throw Error("Unavailable");
    const data = await response.json();
    if (active !== request) return;
    if (!Object.hasOwn(modes,data.mode) || !Array.isArray(data.packets)) throw Error("Invalid packet set");
    const first = byId("login").hidden === false;
    byId("login").hidden = true;
    byId("actions").hidden = false;
    packets = data.packets;
    if (packets.length) {
      if (selected && !packets.some(p => p.id === selected)) throw Error("Decision unavailable");
      if (byId("cases").options.length !== packets.length+1) {
        byId("cases").replaceChildren(new Option("Latest decision",""),
          ...packets.map(option));
      }
      present();
      byId("results").hidden = byId("nav").hidden = byId("export").disabled = false;
    } else {
      clearPacket();
      byId("status").textContent = data.mode === "collecting" ? "Waiting for the first decision…" : "No decisions recorded.";
    }
    byId("mode").textContent = modes[data.mode];
    if (first) (packets.length ? byId("cases") : byId("status")).focus();
    if (data.mode === "collecting") {
      if (remaining-- > 0) timer = setTimeout(() => refresh(false),2000);
      else byId("mode").textContent = "Updates paused · Refresh to resume";
    }
  } catch {
    if (active !== request) return;
    clearPacket();
    byId("actions").hidden = false;
    byId("login").hidden = true;
    showError("Could not read local evidence at " + utc(Date.now()) + ". Check the viewer process and refresh.");
  } finally {
    clearTimeout(deadline);
    if (active === request || !active) {
      byId("refresh").disabled = false;
      active = undefined;
    }
  }
}

// Export the selected historical decision, including collapsed sections and source digests.
function download() {
  const p = current;
  const lines = [
    "AEGIS · Private local application · Recorded decision " + p.id,
    title(p) + " · " + outcomes[p.outcome], "As of " + utc(p.cutoff), p.summary, p.confidence,
    ...p.missing, "", "Next check", p.next_step + " " + p.next_refs.join(" "),
    "", "Timeline", ...p.timeline.map(item => utc(item.time) + " · " + item.label),
    ...["onset","freshness","deployment"].map(id => byId(id).textContent), "",
    "Checkout revision | Requests | Errors | Checkout median | Inventory median | Evidence",
    ...p.cohorts.map(r => [r.revision,r.count,r.errors,ms(r.latency_ms),ms(r.inventory_ms),r.ref].join(" | ")),
    "", "Service | Affected | Requests | Errors | Baseline | Median | Evidence",
    ...p.services.map(r => [r.service,r.count ? r.affected : "unknown",r.count,r.errors,ms(r.baseline_ms),ms(r.latency_ms),r.ref].join(" | ")),
    "", "Possible explanations",
    ...p.candidates.flatMap((item,i) => [`${i+1}. ${item.name}`,item.support,"Counterevidence",item.against,item.refs.join(" ")]),
    "", "Evidence references", ...p.evidence.map(item => [item.ref,item.detail,item.digest].join(" | ")),
  ];
  const link = element("a");
  link.href = URL.createObjectURL(new Blob([lines.join("\n") + "\n"],{type:"text/plain;charset=utf-8"}));
  link.download = "aegis-investigation.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),1000);
}

function select(id) {
  selected = id;
  try {
    present();
  } catch {
    clearPacket();
    showError("This decision has incomplete evidence references. Refresh to retry.");
  }
}

byId("theme").onchange = event => { document.documentElement.dataset.theme = event.target.value; };
byId("login").onsubmit = event => {
  event.preventDefault();
  code = byId("code").value.trim();
  byId("code").value = "";
  refresh(true);
};
byId("cases").onchange = event => select(event.target.value);
for (const [id,step] of [["back",-1],["forward",1]]) {
  byId(id).onclick = () => select(packets[packets.findIndex(p => p.id === current.id)+step].id);
}
byId("refresh").onclick = () => refresh(true);
byId("export").onclick = download;
byId("lock").onclick = lock;
window.addEventListener("pagehide",lock);
