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

const catalog = {};
let useApi = false;

const views = {
  console: document.querySelector("#console"),
  usage: document.querySelector("#usage"),
  architecture: document.querySelector("#architecture"),
};

function show(name) {
  for (const [key, section] of Object.entries(views)) {
    section.hidden = key !== name;
  }
  for (const button of document.querySelectorAll(".nav button")) {
    button.classList.toggle("is-active", button.dataset.view === name);
  }
  history.replaceState(null, "", `#${name}`);
}

for (const button of document.querySelectorAll(".nav button")) {
  button.addEventListener("click", () => show(button.dataset.view));
}

document.querySelectorAll("[data-prompt]").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelector("#message").value = button.dataset.prompt;
    document.querySelector("#ask").requestSubmit();
  });
});

document.querySelector("#ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = document.querySelector("#message").value.trim();
  if (!message || !catalog.facilities) return;
  const request = {
    message,
    project_id: document.querySelector("#project").value,
    user_id: document.querySelector("#user").value.trim() || "analyst.rivera",
    region: document.querySelector("#region").value,
  };
  const run = document.querySelector("#run");
  run.disabled = true;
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
    run.disabled = false;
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
  if (result.flags?.length) bits.push(result.flags.join(", "));
  document.querySelector("#meta").textContent = bits.filter(Boolean).join(" · ");
  document.querySelector("#answer").textContent = result.answer || "";
  const citations = document.querySelector("#citations");
  citations.replaceChildren();
  for (const cite of result.citations || []) {
    const block = document.createElement("div");
    block.className = "cite";
    const title = document.createElement("strong");
    title.textContent = `${cite.doc_id} · ${cite.title}`;
    const excerpt = document.createElement("div");
    excerpt.textContent = cite.excerpt || "";
    block.append(title, excerpt);
    citations.append(block);
  }
  const trace = document.querySelector("#trace");
  trace.replaceChildren();
  for (const step of result.trace || []) trace.append(renderStep(step));
  root.scrollIntoView({ block: "nearest" });
}

function renderStep(step) {
  const item = document.createElement("li");
  const kind = document.createElement("div");
  kind.className = "k";
  if (step.kind === "policy") {
    kind.textContent = step.decision === "refuse" ? "Policy refused" : "Policy allowed";
    item.append(kind, text(step.reason || "Checked region, personal data, and restricted requests."));
    if (step.redactions?.length) {
      item.append(text(`Redacted: ${step.redactions.map((item) => item.type).join(", ")}.`));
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
      item.append(text(`${step.row_count} row(s) from ${step.backend}.`));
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
  pre.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return pre;
}

function renderWeek(summary, target) {
  const requests = summary.requests;
  const tokens = summary.projects.reduce((sum, item) => sum + item.tokens, 0);
  target.innerHTML = `
    <div class="kpis">
      <div class="kpi"><b>${requests}</b><span>Requests</span></div>
      <div class="kpi"><b>${tokens.toLocaleString("en-US")}</b><span>Tokens</span></div>
      <div class="kpi"><b>${summary.controls.refusals}</b><span>Refusals</span></div>
      <div class="kpi"><b>${summary.anomalies.length}</b><span>Anomaly rows</span></div>
    </div>
    <h3>Tokens by project</h3>
    <div class="bars"></div>
    <h3>Anomalies to review</h3>
    <table>
      <thead><tr><th>When</th><th>Project</th><th>User</th><th>Signal</th></tr></thead>
      <tbody></tbody>
    </table>`;
  const bars = target.querySelector(".bars");
  for (const project of summary.projects) {
    const row = document.createElement("div");
    row.className = "bar-row";
    const width = Math.max(4, Math.round((project.tokens / summary.maxTokens) * 100));
    row.innerHTML = `<span>${project.project_id}</span><div class="bar"><i style="width:${width}%"></i></div><span>${project.tokens.toLocaleString("en-US")}</span>`;
    bars.append(row);
  }
  const body = target.querySelector("tbody");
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
      mark.textContent = flag;
      signal.append(mark);
    }
    if (item.detail) signal.append(document.createTextNode(` ${item.detail}`));
    row.append(when, project, user, signal);
    body.append(row);
  }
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
          "This page is calling the local Aegis service. The model is still simulated unless AEGIS_LLM_MODE=vertex. Usage updates after each question.";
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
  console.error(error);
});
