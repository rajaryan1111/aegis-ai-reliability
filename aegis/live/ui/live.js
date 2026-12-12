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

function openReference(index) {
  byId("sources").open = true;
  byId("ref-" + index).focus();
}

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
      openReference(index);
    });
    return link;
  });
}

const canCompare = row => row.count > 0 && row.baseline_ms != null && row.latency_ms != null;

function measurements(rows, cohort) {
  const body = byId(cohort ? "revisions" : "health");
  const headings = body.closest("table").tHead.rows[0].cells;
  const maximum = Math.max(1,...rows.flatMap(r => [r.latency_ms,r.inventory_ms ?? 0]));
  for (const r of rows) {
    const row = body.insertRow();
    const label = element("th",cohort ? r.revision : r.service);
    label.scope = "row";
    if (!cohort) label.append(element("span",canCompare(r) ? (r.affected ? "Affected" : "No breach") : "Unknown",
      canCompare(r) && r.affected ? "warn" : "muted"));
    row.append(label);
    const times = cohort ? [r.latency_ms,r.inventory_ms] : [r.baseline_ms,r.latency_ms];
    for (const value of [r.count,r.errors,...times]) {
      const cell = row.insertCell();
      cell.dataset.label = headings[cell.cellIndex].textContent;
      const latency = cell.cellIndex >= 3;
      cell.textContent = latency ? ms(value) : value ?? "—";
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

// Match whole questions only. Free-form input never reaches a network or model.
const questions = {
  support:["What supports this explanation?", "What evidence supports the hypothesis?"],
  uncertainty:["Why is the diagnosis uncertain?", "How reliable is this decision?"],
  review:["What recovery should a human review?", "Is recovery authorized?"],
  difference:["How do these incidents differ?", "Compare the selected incidents"],
  revisions:["Compare checkout revisions", "How do v1 and v2 compare?"],
  why:["Why did checkout latency increase?", "Why is checkout slow?", "What happened?"],
  deployment:["Did the latest deployment cause this incident?", "Was it the deployment?", "What changed?"],
  affected:["Which services are affected?", "What is affected?"],
  against:["What evidence contradicts the current hypothesis?", "What is the counterevidence?"],
  missing:["What telemetry is missing?", "What data is missing?"],
  next:["What should I investigate next?", "What should I check next?"],
  similar:["Have similar incidents occurred before?", "Are there similar incidents?"],
};
const normalize = q => q.trim().toLowerCase().replace(/\?$/, "").replace(/ +/g, " ");

function strength(p) {
  if (p.outcome === "abstain" || p.missing.length) return "Incomplete or conflicting evidence. Resolve the gaps before assigning cause.";
  if (p.outcome === "healthy") return "No threshold crossing in this sample. Small or intermittent changes can go undetected.";
  return "Investigative lead only. Time attributed to a service can include unobserved resource waits.";
}

function citedAnswer(p,key) {
  const lead = p.candidates[0];
  if (key === "revisions") return revisionAnswer(p);
  if (key === "support" && lead) return {text:lead.support, refs:lead.refs};
  if (key === "review") return {
    text:"No recovery is authorized here. " + p.next_step + " Any isolated action needs a separate scoped human approval and independent observation.",
    refs:p.next_refs,
  };
  if (key === "uncertainty") return {
    text:strength(p) + " " + p.confidence,
    refs:[...new Set([...(lead?.refs || []),...p.next_refs])],
  };
  if (key === "difference") {
    const prior = priorDecisions(p).find(item => item.id === byId("earlier").value);
    if (!prior) return null;
    const rows = compareDecisions(p,prior);
    return {text:prior.id+" to "+p.id+" · "+rows.map(r=>r.service+" — "+r.difference).join(". ")+
      ". Check request counts and both evidence columns in the open comparison.",
      refs:rows.map(r=>r.ref)};
  }
  return p.answers[key];
}

function answerQuestion(p) {
  const q = normalize(byId("question").value);
  const key = Object.keys(questions).find(k => questions[k].some(item => normalize(item) === q));
  const answer = key && citedAnswer(p,key);
  const panel = byId("answer");
  if (!answer?.text || !answer.refs?.length ||
      !answer.refs.every(ref => p.evidence.some(e => e.ref === ref))) {
    panel.textContent = "No cited answer is available. Choose a supported question above.";
    return;
  }
  panel.replaceChildren(answer.text, " ", ...refs(answer.refs));
  if (key === "difference") {
    byId("comparePast").open = true;
    const link = element("a","Evidence from both decisions","ref");
    link.href = "#comparePast";
    panel.append(" ",link);
  }
}

function questionPanel(p) {
  if (!p.answers) return;
  byId("questions").hidden = false;
  for (const [key, labels] of Object.entries(questions)) {
    if (!citedAnswer(p,key)) continue;
    const button = element("button", labels[0]);
    button.setAttribute("aria-label",labels[0]);
    button.onclick = () => {
      byId("question").value = labels[0];
      answerQuestion(p);
    };
    byId("prompts").append(button);
  }
  byId("ask").onsubmit = event => {
    event.preventDefault();
    answerQuestion(p);
  };
  byId("question").oninput = () => byId("answer").replaceChildren();
}

function jump(p, context) {
  const button = element("button", title(p) + " · " + outcomes[p.outcome]);
  button.onclick = () => {
    byId("history").open = false;
    select(p.id);
    byId("decision").focus();
  };
  const row = element("li");
  row.append(button, element("span", context, "muted"));
  return row;
}

// Work only with the verified prefix already displayed in this viewer.
function priorDecisions(p) {
  const index = packets.findIndex(item => item.id === p.id);
  if (index <= 0) return [];
  return packets.slice(0,index).reverse().filter(item =>
    Date.parse(item.cutoff) < Date.parse(p.cutoff) &&
    item.source_kind === p.source_kind && item.id !== p.id);
}

function compareDecisions(p, previous) {
  return p.services.flatMap(now => {
    const old = previous.services.find(row => row.service === now.service);
    const evidence = previous.evidence.find(item => item.ref === old?.ref);
    if (!old || !evidence || !p.evidence.some(item => item.ref === now.ref)) return [];
    // Never interpret missing rows, partial cuts or unmatched ranges as improvements.
    const complete = [now,old].every(r => r.count > 0 && Number.isFinite(r.latency_ms)) &&
      [p,previous].every(x => x.expected == null || x.received === x.expected) &&
      [p,previous].every(x => !x.sources || x.sources[0]?.status === "ok");
    const describe = r => r.count > 0
      ? ms(r.latency_ms) + " · " + (r.errors ?? "—") + "/" + r.count + " errors"
      : "Unavailable";
    const delta = complete ? now.latency_ms - old.latency_ms : null;
    const difference = delta == null ? "Incomplete data" :
      delta === 0 ? "Unchanged median" : ms(Math.abs(delta)) + (delta > 0 ? " higher" : " lower");
    return [{service:now.service, before:describe(old), after:describe(now), difference,
      ref:now.ref, earlier:evidence}];
  });
}

function showComparison(p) {
  const prior = priorDecisions(p);
  if (!prior.length) return;
  const chooser = byId("earlier");
  byId("comparePast").hidden = false;
  chooser.replaceChildren(...prior.map(option));
  const render = () => {
    const previous = prior.find(item => item.id === chooser.value);
    const body = byId("differences");
    body.replaceChildren();
    byId("oldEvidence").replaceChildren();
    byId("earlierCutoff").textContent = "";
    if (!previous) return;
    byId("earlierCutoff").textContent = "Earlier " + previous.id + " · " + utc(previous.cutoff)
      + "   /   Selected " + p.id + " · " + utc(p.cutoff);
    const rows = compareDecisions(p,previous);
    for (const item of rows) {
      const row = body.insertRow();
      const label = element("th",item.service);
      label.scope = "row";
      row.append(label);
      for (const [name,text] of [["Earlier",item.before],["Selected",item.after],["Median change",item.difference]]) {
        const cell = row.insertCell();
        cell.dataset.label = name;
        cell.textContent = text;
      }
      const evidence = element("li");
      evidence.id = "prior-" + row.rowIndex;
      evidence.tabIndex = -1;
      evidence.append(element("strong",previous.id+" / "+item.earlier.ref+" · "),
        item.earlier.detail,element("code",item.earlier.digest));
      byId("oldEvidence").append(evidence);
      const link = element("a",previous.id+" · "+item.earlier.ref,"ref");
      link.href = "#" + evidence.id;
      link.setAttribute("aria-label","Earlier " + item.service + " evidence " + item.earlier.ref);
      link.onclick = event => {
        event.preventDefault();
        byId("oldSources").open = true;
        evidence.focus();
      };
      const cell = row.insertCell();
      cell.dataset.label = "Earlier / selected";
      const [selectedLink] = refs([item.ref]);
      selectedLink.textContent = p.id+" · "+item.ref;
      selectedLink.setAttribute("aria-label","Selected "+item.service+" evidence "+item.ref);
      cell.append(link," / ",selectedLink);
    }
  };
  chooser.onchange = () => {
    byId("answer").replaceChildren();
    render();
  };
  render();
}

function comparisonReport(p) {
  if (!byId("comparePast").open) return [];
  const prior = priorDecisions(p).find(item => item.id === byId("earlier").value);
  if (!prior) return [];
  const rows = compareDecisions(p,prior);
  return ["", "Observed comparison · " + prior.id + " to " + p.id,
    "Earlier cutoff " + utc(prior.cutoff), byId("comparisonLimit").textContent,
    "Service | Earlier | Selected | Median change | Earlier ref | Selected ref",
    ...rows.map(r => [r.service,r.before,r.after,r.difference,prior.id+"/"+r.earlier.ref,p.id+"/"+r.ref].join(" | ")),
    "Earlier evidence", ...rows.map(r => [prior.id+"/"+r.earlier.ref,r.earlier.detail,r.earlier.digest].join(" | "))];
}

function revisionAnswer(p) {
  const v1 = p.cohorts.find(c => c.revision === "v1");
  const v2 = p.cohorts.find(c => c.revision === "v2");
  if (![v1,v2].every(c => c?.count > 0 && Number.isFinite(c.latency_ms))) return;
  const describe = c => c.revision + " median " + ms(c.latency_ms)
    + " across " + c.count + " requests (" + c.errors + " errors).";
  return {text:describe(v1)+" "+describe(v2)+" "+p.confidence,
    refs:[v1.ref,v2.ref,...(p.missing.length ? p.next_refs : [])]};
}

function showHistory() {
  const query = byId("search").value.trim().toLowerCase();
  const matches = [];
  let count = 0;
  for (const p of packets) {
    const fields = [p.id, title(p), p.cutoff, p.summary, outcomes[p.outcome],
      ...p.services.filter(s=>s.affected).map(s=>s.service),
      ...(p.releases ?? []).flatMap(r => [r.sha, r.revision, r.service])];
    const citations = [];
    if (query) p.evidence.forEach((entry,index) => {
      if (entry.ref.toLowerCase() !== query && !entry.detail.toLowerCase().includes(query)) return;
      const label = "Case " + p.case + " · Decision " + p.version + " · Evidence " + entry.ref;
      const button = element("button",entry.ref + " · " + entry.detail,"citation");
      button.setAttribute("aria-label",label + " · " + entry.detail);
      button.onclick = () => {
        byId("history").open = false;
        select(p.id);
        if (current?.id === p.id) openReference(index);
      };
      citations.push(button);
    });
    if (!citations.length && !fields.join(" ").toLowerCase().includes(query)) continue;
    const row = jump(p, utc(p.cutoff)+" · "+p.summary);
    row.append(...citations);
    matches.push(row);
    count += citations.length;
  }
  byId("matchCount").textContent = matches.length
    ? matches.length + " of " + packets.length + " saved decisions" +
      (count ? " · " + count + (count === 1 ? " matching reference" : " matching references") : "")
    : "No matching decisions. Try another service or clear the search.";
  byId("found").replaceChildren(...matches.reverse());
  byId("found").scrollTop = 0;
}

function safeGrafana(value, labels) {
  if (!value) return;
  try {
    const url = new URL(value);
    if (url.username || url.password) return;
    if (url.protocol === "https:" || (url.protocol === "http:" && url.hostname === "127.0.0.1")) {
      const range = byId("grafana");
      range.href = url.href;
      range.hidden = false;
      if (!labels) return;
      for (const row of byId("health").rows) {
        const label = row.cells[0].firstChild;
        const service = label.textContent;
        if (!Object.hasOwn(labels, service)) continue;
        const target = new URL(url.href);
        target.searchParams.set("var-service", labels[service]);
        target.searchParams.set("timezone", "utc");
        const link = range.cloneNode(false);
        link.removeAttribute("id");
        link.textContent = service + " ↗";
        link.setAttribute("aria-label", "View " + service + " in Grafana");
        link.href = target.href;
        label.replaceWith(link);
      }
    }
  } catch { /* Omit a malformed optional link without suppressing evidence. */ }
}

function addSources(p) {
  if (p.sources?.length) {
    byId("sourceInfo").hidden = false;
    const state = byId("sourceStatus");
    state.textContent = p.sources.map(s=>s.name + " · " + s.status.replaceAll("_", " ")).join(" / ");
    state.classList.toggle("warn", p.sources.some(s=>!["ok","healthy"].includes(s.status)));
    const sourceRows = byId("sourceRows");
    const details = byId("sourceInfo");
    for (const source of p.sources) {
      const line = element("li");
      const arrival = source.arrival ? "Arrived " + utc(source.arrival) : "No arrival recorded";
      line.append(element("strong",source.name + " · " + source.status), " ", source.message,
        element("span",arrival,"muted"));
      sourceRows.append(line);
    }
    // Closed disclosures must not precede the first usable evidence link.
    details.ontoggle = () => {
      if (!details.isConnected) return;
      for (const [index, row] of [...sourceRows.children].entries()) {
        row.querySelector("a")?.remove();
        if (details.open) row.append(...refs([p.sources[index].ref]));
      }
    };
  }
  safeGrafana(p.grafana, p.grafana_labels);
  if (p.releases && !p.releases.length) byId("releaseGap").hidden = false;
  for (const r of p.releases ?? []) {
    const line = element("li");
    line.append(element("strong",r.service + " · " + r.revision + " · " + r.state),
      element("span", utc(r.time) + " · " + r.environment, "muted"),
      element("code",r.sha), ...refs([r.ref]));
    byId("changes").append(line);
  }
}

function showObservation(o) {
  const line = element("li");
  const timing = "Event " + utc(o.time) + " · Arrived " + (o.arrival ? utc(o.arrival) : "—");
  const requests = o.requests === 1 ? "1 request" : (o.requests ?? "—") + " requests";
  const errors = o.errors === 1 ? "1 error" : (o.errors ?? "—") + " errors";
  const details = requests + " · " + errors + " · " + ms(o.latency_ms);
  line.append(element("strong",o.source+" · "+o.service+" · "+o.revision),
    element("span",details),element("span",timing,"muted"), ...refs([o.ref]));
  return line;
}

function addContext(p) {
  const edges = (p.edges ?? []).filter(e => ["observed","stale"].includes(e.state));
  byId("topology").textContent = edges.length ? "Linked spans at this cutoff. The count shows matching calls." : "No verified trace links available.";
  for (const edge of edges) {
    const line = element("li");
    line.append(element("strong",edge.source),element("span"," calls ","muted"),element("strong",edge.target),
      element("span",edge.count + " · " + edge.state, edge.state==="stale" ? "warn" : "muted"), ...refs([edge.ref]));
    byId("edges").append(line);
  }
  for (const match of p.similar ?? []) {
    const earlier = packets.find(item => item.id === match.id && Date.parse(item.cutoff) < Date.parse(p.cutoff));
    if (earlier) byId("matches").append(jump(earlier,match.reason));
  }
  byId("past").hidden = !byId("matches").childElementCount;
  if (p.observations?.length) {
    const raw = byId("raw");
    raw.hidden = false;
    raw.querySelector("summary").textContent = "Inspect observations (" + p.observations.length + ")";
    raw.ontoggle = () => {
      const rows = byId("openRows");
      if (raw.open && raw.isConnected && !rows.childElementCount) rows.append(...p.observations.map(showObservation));
    };
  }
}

// Explain the signed category. Never infer severity from rounded display values.
function explainSeverity(p) {
  const affected = p.services.filter(s => s.affected);
  if (affected.length) {
    byId("signals").append(element("strong","Flagged services  "),
      affected.map(s => s.service).join(", "), " ", ...refs([...new Set(affected.map(s => s.ref))]));
  }
  const basis = {
    High:"High severity means at least 1 in 4 requests failed on a flagged service.",
    Moderate:"Moderate severity means fewer than 1 in 4 requests failed on each flagged service.",
    None:"None means no service crossed the threshold in this window.",
    Unknown:"Unknown means the available observations cannot establish severity.",
  };
  byId("reason").textContent = basis[p.severity] + " A service is flagged when median latency rises by at least 25 ms or the error rate rises by at least 25 percentage points from baseline. Customer impact is unverified.";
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
  byId("environment").textContent = p.source_kind || "Local test environment";
  current = p;
  byId("packet").replaceWith(blank.cloneNode(true));
  byId("results").dataset.outcome = p.outcome;
  byId("classification").textContent = title(p) + " · " + outcomes[p.outcome];
  byId("classification").classList.toggle("warn", p.outcome !== "healthy");
  byId("cutoff").textContent = "As of " + utc(p.cutoff);
  byId("summary").textContent = p.summary;
  byId("confidence").textContent = strength(p) + " " + p.confidence;
  explainSeverity(p);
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
  const availability = p.expected == null ? "Metric samples" : p.received + " of " + p.expected + " spans received";
  byId("freshness").textContent = availability + " · Latest signal age at cutoff " + ms(p.freshness_ms);
  byId("deployment").textContent = p.deployment ? "v2 rollout at " + utc(p.deployment) : "No deployment marker available";
  if (!p.cohorts.length) {
    byId("comparisonTitle").textContent = "Deployment context";
    byId("comparison").querySelector("table").hidden = true;
    byId("deployment").textContent = p.deployment ? "Change at " + utc(p.deployment) : "No confirmed deployment in this window.";
    byId("revisionHint").textContent = p.association || "The source does not provide matched exposure by revision. Timing alone cannot establish cause.";
    byId("serviceHint").textContent = "Request totals cover the second half of the range. Times are medians of recording-rule medians. A dash marks missing data.";
  }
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
  addSources(p);
  addContext(p);
  showComparison(p);
  questionPanel(p);
}

function clearPacket() {
  current = undefined;
  packets = [];
  byId("packet").replaceWith(blank.cloneNode(true));
  byId("cases").replaceChildren();
  byId("environment").textContent = "Local workspace";
  byId("found").replaceChildren();
  byId("search").value = byId("matchCount").textContent = "";
  byId("history").open = false;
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
  byId("login").hidden = byId("setup").hidden = false;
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
  if (!byId("login").hidden) byId("status").textContent = "Checking local access…";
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
    byId("login").hidden = byId("setup").hidden = true;
    byId("actions").hidden = false;
    packets = data.packets;
    if (packets.length) {
      if (selected && !packets.some(p => p.id === selected)) throw Error("Decision unavailable");
      if (byId("cases").options.length !== packets.length+1) {
        byId("cases").replaceChildren(new Option("Latest decision",""),
          ...packets.map(option));
        if (byId("history").open) showHistory();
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
    byId("login").hidden = byId("setup").hidden = true;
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
    p.source_kind || "Owned local test environment",
    "Data sources", ...(p.sources || [{name:"OpenTelemetry",message:"Local spans"}]).map(s => [s.name,s.status,s.message,s.arrival,s.ref].join(" | ")),
    title(p) + " · " + outcomes[p.outcome], "As of " + utc(p.cutoff), "Working assessment", p.summary, strength(p), p.confidence,
    byId("reason").textContent,
    "Unresolved questions", ...p.missing,
    "Confirm affected users, impact and attribution separately. No recovery is authorized by this report.",
    "", "Next check", p.next_step + " " + p.next_refs.join(" "),
    "", "Observed timeline", ...p.timeline.map(item => utc(item.time) + " · " + item.label),
    ...["onset","freshness","deployment"].map(id => byId(id).textContent), "",
    ...(p.releases ?? []).map(r => [r.service,r.environment,r.revision,r.sha,r.time,r.state,r.ref].join(" | ")),
    p.cohorts.length ? "Checkout revision | Requests | Errors | Checkout median | Inventory median | Evidence"
      : "No matched revision exposure.",
    ...p.cohorts.map(r => [r.revision,r.count,r.errors,ms(r.latency_ms),ms(r.inventory_ms),r.ref].join(" | ")),
    "", "Service | Affected | Requests | Errors | Baseline | Median | Evidence",
    ...p.services.map(r => [r.service,canCompare(r) ? r.affected : "unknown",r.count ?? "—",r.errors ?? "—",ms(r.baseline_ms),ms(r.latency_ms),r.ref].join(" | ")),
    byId("serviceHint").textContent,
    "", "Dependencies", byId("topology").textContent,
    ...(p.edges ?? []).map(e => [e.source,e.target,e.state,e.count,e.ref].join(" | ")),
    "", "Possible explanations",
    ...p.candidates.flatMap((item,i) => [`${i+1}. ${item.name}`,item.support,"Counterevidence",item.against,item.refs.join(" ")]),
    ...(p.similar?.length ? ["", "Earlier matching observations", ...p.similar.map(m=>m.id+" · "+m.reason)] : []),
    ...comparisonReport(p),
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

byId("history").ontoggle = () => {
  if (byId("history").open) {
    showHistory();
    byId("search").focus();
  } else {
    byId("found").replaceChildren();
  }
};
byId("search").oninput = showHistory;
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
