import { runAgent, summarizeAudit } from "./engine.js";

const FILES = [
  "facilities.json",
  "emissions.json",
  "corpus.json",
  "policy_rules.json",
  "pii_patterns.json",
  "tenants.json",
  "audit_sample.json",
];

const VIEW_TITLES = {
  console: "Aegis: Governed AI Agent Platform",
  usage: "Usage · Aegis",
  architecture: "Production design · Aegis",
};

const FLAG_LABELS = {
  region_denied: "Region denied",
  high_token_use: "High token use",
  tool_error: "Tool error",
  unknown_project: "Unknown project",
  off_hours: "Off hours",
  model_error: "Model error",
  repeated_refusal: "Repeated refusals",
  pii_redacted: "Personal data redacted",
};

const catalog = {};
let useApi = false;
let running = false;

const views = {
  console: document.querySelector("#console"),
  usage: document.querySelector("#usage"),
  architecture: document.querySelector("#architecture"),
};

const tabs = [...document.querySelectorAll('[role="tab"]')];

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function announce(message) {
  const live = document.querySelector("#live-status");
  live.textContent = "";
  window.requestAnimationFrame(() => {
    live.textContent = message;
  });
}

function show(name, { focusTab = false } = {}) {
  if (!views[name]) return;
  for (const [key, section] of Object.entries(views)) {
    const selected = key === name;
    section.hidden = !selected;
    section.tabIndex = selected ? 0 : -1;
  }
  for (const tab of tabs) {
    const selected = tab.dataset.view === name;
    tab.classList.toggle("is-active", selected);
    tab.setAttribute("aria-selected", selected ? "true" : "false");
    tab.tabIndex = selected ? 0 : -1;
    if (selected && focusTab) tab.focus();
  }
  document.title = VIEW_TITLES[name] || VIEW_TITLES.console;
  history.replaceState(null, "", `#${name}`);
}

function moveTab(current, delta) {
  const index = tabs.indexOf(current);
  const next = tabs[(index + delta + tabs.length) % tabs.length];
  show(next.dataset.view, { focusTab: true });
}

for (const tab of tabs) {
  tab.addEventListener("click", () => show(tab.dataset.view));
  tab.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      event.preventDefault();
      moveTab(tab, 1);
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      event.preventDefault();
      moveTab(tab, -1);
    } else if (event.key === "Home") {
      event.preventDefault();
      show(tabs[0].dataset.view, { focusTab: true });
    } else if (event.key === "End") {
      event.preventDefault();
      show(tabs[tabs.length - 1].dataset.view, { focusTab: true });
    }
  });
}

window.addEventListener("hashchange", () => {
  const name = location.hash.replace("#", "");
  if (views[name]) show(name);
});

document.querySelector(".brand").addEventListener("click", (event) => {
  event.preventDefault();
  show("console");
  document.querySelector("#console").focus();
});

document.querySelectorAll("[data-prompt]").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelector("#message").value = button.dataset.prompt;
    document.querySelector("#ask").requestSubmit();
  });
});

document.querySelector("#ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = document.querySelector("#message").value.trim();
  if (!message || !catalog.facilities || running) return;
  const request = {
    message,
    project_id: document.querySelector("#project").value,
    user_id: document.querySelector("#user").value.trim() || "analyst.rivera",
    region: document.querySelector("#region").value,
  };
  const run = document.querySelector("#run");
  const form = document.querySelector("#ask");
  running = true;
  run.setAttribute("aria-busy", "true");
  form.setAttribute("aria-busy", "true");
  announce("Running the agent.");
  try {
    const result = useApi ? await askApi(request) : runAgent(request, catalog);
    renderResult(result);
    if (useApi) await refreshSession();
  } catch (error) {
    renderResult({
      decision: "error",
      answer: "The local agent could not be reached, so nothing was estimated.",
      model: "unavailable",
      simulated: true,
      flags: [],
      citations: [],
      trace: [],
      redactions: [],
      prompt_tokens: 0,
      output_tokens: 0,
    });
    console.error(error);
  } finally {
    running = false;
    run.removeAttribute("aria-busy");
    form.removeAttribute("aria-busy");
  }
});

async function askApi(request) {
  const response = await fetch("/v1/agent/query", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    return {
      decision: "error",
      answer: detail.detail || "The agent returned an error.",
      model: "fake-gemini-flash",
      simulated: true,
      flags: ["model_error"],
      citations: [],
      trace: [],
      redactions: [],
      prompt_tokens: 0,
      output_tokens: 0,
    };
  }
  return response.json();
}

function renderResult(result) {
  const root = document.querySelector("#result");
  root.hidden = false;
  const decision = document.querySelector("#decision");
  decision.className = `decision ${result.decision === "allow" ? "allow" : "refuse"}`;
  const label = { allow: "Answered", refuse: "Refused", error: "Error" }[result.decision] || result.decision;
  decision.textContent = label;
  const bits = [
    result.simulated ? "Simulated model" : "Vertex AI",
    result.model,
    `${result.prompt_tokens || 0}+${result.output_tokens || 0} tokens`,
  ];
  if (result.flags?.length) bits.push(result.flags.map((flag) => FLAG_LABELS[flag] || flag).join(", "));
  document.querySelector("#meta").textContent = bits.filter(Boolean).join(" · ");
  document.querySelector("#answer").textContent = result.answer || "";
  const citations = document.querySelector("#citations");
  citations.replaceChildren();
  if (result.citations?.length) {
    const heading = document.createElement("h3");
    heading.id = "citations-title";
    heading.textContent = "Citations";
    const list = document.createElement("ul");
    list.className = "cite-list";
    list.setAttribute("aria-labelledby", "citations-title");
    for (const cite of result.citations) {
      const item = document.createElement("li");
      item.className = "cite";
      const title = document.createElement("strong");
      title.textContent = `${cite.doc_id} · ${cite.title}`;
      const excerpt = document.createElement("div");
      excerpt.textContent = cite.excerpt || "";
      item.append(title, excerpt);
      list.append(item);
    }
    citations.append(heading, list);
  }
  const trace = document.querySelector("#trace");
  const traceTitle = document.querySelector("#trace-title");
  trace.replaceChildren();
  for (const step of result.trace || []) trace.append(renderStep(step));
  const hasTrace = Boolean(result.trace?.length);
  traceTitle.hidden = !hasTrace;
  trace.hidden = !hasTrace;
  announce(`${label}. ${result.answer || ""}`.trim());
  root.focus({ preventScroll: true });
  root.scrollIntoView({ block: "nearest", behavior: prefersReducedMotion() ? "auto" : "smooth" });
}

function renderStep(step) {
  const item = document.createElement("li");
  const kind = document.createElement("div");
  kind.className = "k";
  if (step.kind === "policy") {
    kind.textContent = step.decision === "refuse" ? "Policy refused" : "Policy allowed";
    item.append(kind, text(step.reason || "Checked region, personal data, and restricted requests."));
    if (step.redactions?.length) {
      item.append(text(`Redacted: ${step.redactions.map((entry) => entry.type).join(", ")}.`));
    }
  } else if (step.kind === "model") {
    kind.textContent = step.action === "tool_call" ? `Model selected ${step.tool}` : "Model wrote the answer";
    item.append(kind, text(`${step.model} · ${step.prompt_tokens} in / ${step.output_tokens} out · ${step.region}`));
    if (step.arguments) item.append(code(step.arguments));
  } else if (step.kind === "tool") {
    kind.textContent = `${step.tool} · ${step.status}`;
    item.append(kind);
    if (step.status === "error") {
      const err = document.createElement("div");
      err.className = "err";
      err.textContent = step.message || step.error_code || "Tool error";
      item.append(err);
    } else if (step.rows?.length) {
      item.append(text(`${step.row_count} ${step.row_count === 1 ? "row" : "rows"} from ${step.backend}.`));
      item.append(code(step.rows));
      if (step.sql) item.append(code(step.sql));
    } else if (step.citations?.length) {
      item.append(text(step.citations.map((cite) => cite.doc_id).join(", ")));
    } else if (step.converted != null) {
      item.append(text(`${step.value} ${step.from_label} = ${step.converted} ${step.to_label}`));
    }
  }
  return item;
}

function text(value) {
  const node = document.createElement("div");
  node.textContent = value;
  return node;
}

function code(value) {
  const pre = document.createElement("pre");
  pre.tabIndex = 0;
  pre.setAttribute("aria-label", "Tool output");
  pre.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return pre;
}

function wrapTable(table, label) {
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  wrap.tabIndex = 0;
  wrap.setAttribute("role", "region");
  wrap.setAttribute("aria-label", label);
  wrap.append(table);
  return wrap;
}

function renderWeek(summary, target) {
  const requests = summary.requests;
  const tokens = summary.projects.reduce((sum, item) => sum + item.tokens, 0);
  target.replaceChildren();

  const summaryLine = document.createElement("ul");
  summaryLine.className = "summary";
  for (const [value, caption] of [
    [String(requests), "requests"],
    [tokens.toLocaleString("en-US"), "tokens"],
    [String(summary.controls.refusals), "refusals"],
    [String(summary.anomalies.length), "anomalies"],
  ]) {
    const item = document.createElement("li");
    const figure = document.createElement("strong");
    figure.textContent = value;
    item.append(figure, document.createTextNode(caption));
    summaryLine.append(item);
  }

  const tokensHeading = document.createElement("h3");
  tokensHeading.textContent = "Tokens by project";
  const bars = document.createElement("div");
  bars.className = "bars";
  bars.setAttribute("role", "list");
  bars.setAttribute("aria-label", "Tokens by project");
  for (const project of summary.projects) {
    const row = document.createElement("div");
    row.className = "bar-row";
    row.setAttribute("role", "listitem");
    const width = Math.max(4, Math.round((project.tokens / summary.maxTokens) * 100));
    const name = document.createElement("span");
    name.textContent = project.project_id;
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.setAttribute("aria-hidden", "true");
    const fill = document.createElement("i");
    fill.style.width = `${width}%`;
    bar.append(fill);
    const count = document.createElement("span");
    count.textContent = project.tokens.toLocaleString("en-US");
    row.append(name, bar, count);
    bars.append(row);
  }

  const anomalyHeading = document.createElement("h3");
  anomalyHeading.id = `${target.id}-anomalies`;
  anomalyHeading.textContent = "Anomalies to review";
  const table = document.createElement("table");
  table.className = "usage-table";
  table.setAttribute("aria-labelledby", anomalyHeading.id);
  const caption = document.createElement("caption");
  caption.className = "visually-hidden";
  caption.textContent = "Anomalies to review";
  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const heading of ["When", "Project", "User", "Signal"]) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = heading;
    headRow.append(th);
  }
  thead.append(headRow);
  const body = document.createElement("tbody");
  for (const item of summary.anomalies) {
    const row = document.createElement("tr");
    const when = document.createElement("td");
    when.textContent = item.ts ? item.ts.replace("T", " ").replace("-06:00", "") : "week";
    const project = document.createElement("td");
    project.textContent = item.project_id || "—";
    const user = document.createElement("td");
    user.textContent = item.user_id || "—";
    const signal = document.createElement("td");
    for (const flag of item.flags || []) {
      const mark = document.createElement("span");
      mark.className = "flag";
      mark.textContent = FLAG_LABELS[flag] || flag;
      signal.append(mark);
    }
    if (item.detail) signal.append(document.createTextNode(` ${item.detail}`));
    row.append(when, project, user, signal);
    body.append(row);
  }
  table.append(caption, thead, body);
  target.append(summaryLine, tokensHeading, bars, anomalyHeading, wrapTable(table, "Anomalies to review"));
}

async function refreshSession() {
  const response = await fetch("/v1/audit/summary");
  if (!response.ok) return;
  const payload = await response.json();
  const summaries = (payload.events || []).filter((event) => event.phase === "summary");
  if (!summaries.length) return;
  const panel = document.querySelector("#session");
  panel.hidden = false;
  renderWeek(summarizeAudit(summaries), document.querySelector("#session-body"));
  announce("Local session usage updated.");
}

async function boot() {
  const loaded = await Promise.all(FILES.map(async (name) => {
    const response = await fetch(`data/${name}`);
    if (!response.ok) throw new Error(name);
    return [name.replace(".json", "").replace("policy_rules", "policy").replace("pii_patterns", "pii"), await response.json()];
  }));
  for (const [key, value] of loaded) catalog[key] = value;
  renderWeek(summarizeAudit(catalog.audit_sample.events), document.querySelector("#week"));
  if (location.hostname === "localhost" || location.hostname === "127.0.0.1") {
    try {
      const health = await fetch("/health");
      if (health.ok) {
        useApi = true;
        const body = await health.json();
        document.querySelector("#mode-pill").textContent = body.simulated ? "Local agent · simulated model" : "Local agent · Vertex AI";
        document.querySelector("#mode-banner").textContent =
          "Calling the local Aegis service.";
        await refreshSession();
      }
    } catch {
      useApi = false;
    }
  }
  const initial = location.hash.replace("#", "");
  if (views[initial]) show(initial);
}

boot().catch((error) => {
  document.querySelector("#mode-banner").textContent = "The demo catalog failed to load.";
  announce("The demo catalog failed to load.");
  console.error(error);
});
