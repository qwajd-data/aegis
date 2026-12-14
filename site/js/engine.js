/**
 * Browser copy of the local Aegis loop.
 * Production calls Vertex AI Gemini; this file is the simulated model used on GitHub Pages.
 * Keep it aligned with src/aegis (tests/js/engine.test.mjs runs the shared scenarios).
 */

const STOPWORDS = new Set(
  `a an the of to and for in on what how should we is are were was which did
   from with our this that be or by do does cite approved document please show
   me tell about at as if into over after before than then not your their its
   it use using`.split(/\s+/),
);

const SKIP_NAMES = new Set(
  `what how show convert ignore email process the scope tell please which why
   when where turn cite approved document personal data`.split(/\s+/),
);

const EMISSION_HINTS = [
  "emission", "co2", "ghg", "methane", "ch4", "n2o", "nitrous", "scope",
  "greenhouse", "inventory", "carbon",
];
const REG_HINTS = [
  "regulation", "regulatory", "policy", "permit", "cfr", "methodology", "standard",
  "guidance", "cite", "citation", "compliance", "subpart", "method", "quantify",
  "procedure", "requirement", "document", "consequences",
];

const UNIT_PATTERN =
  "short tons|metric tons|standard cubic feet|tco2e|tonnes|tonne|pounds|pound|kilograms|kilogram|mmbtu|therms|therm|mwh|gj|lbs|lb|kg|scf|tons|ton";
const UNIT_RE = new RegExp(UNIT_PATTERN, "i");
const NUMERIC_RE = new RegExp(`(-?\\d+(?:\\.\\d+)?)\\s+(${UNIT_PATTERN})\\b`, "i");
const TO_UNIT_RE = new RegExp(`\\bto\\s+(${UNIT_PATTERN})\\b`, "gi");
const IN_UNIT_RE = new RegExp(`\\bin\\s+(${UNIT_PATTERN})\\b`, "gi");
const FROM_UNIT_RE = new RegExp(`\\bfrom\\s+(${UNIT_PATTERN})\\b`, "i");
const YEAR_RE = /\b(20\d{2})\b/g;
const PROPER_RE = /\b([A-Z][a-zA-Z0-9'&.-]*(?:\s+[A-Z][a-zA-Z0-9'&.-]*)*)/g;
const ALL_RE = /\b(which facility|all facilities|every facility|highest|lowest)\b/i;
const ALL_TOPIC_RE = /\b(facilit|emission|methane|co2|inventory|ch4|ghg)\b/i;
const REGION_RE = /\b((?:us|europe|asia|australia|southamerica|northamerica|me|africa)-[a-z]+[0-9]{1,2})\b/gi;

const MMBTU_TO_GJ = 1.05505585262;
const MASS_TO_KG = { tonnes: 1000, short_tons: 907.18474, pounds: 0.45359237, kilograms: 1 };
const ENERGY_TO_GJ = { mmbtu: MMBTU_TO_GJ, gj: 1, mwh: 3.6, therms: MMBTU_TO_GJ / 10 };
const SCF_TO_KG = 0.01918;
const CANONICAL = {
  "short tons": "short_tons", tons: "short_tons", ton: "short_tons", "metric tons": "tonnes",
  tonnes: "tonnes", tonne: "tonnes", tco2e: "tonnes", pounds: "pounds", pound: "pounds",
  lbs: "pounds", lb: "pounds", kg: "kilograms", kilograms: "kilograms", kilogram: "kilograms",
  mmbtu: "mmbtu", gj: "gj", mwh: "mwh", therms: "therms", therm: "therms", scf: "scf",
  "standard cubic feet": "scf",
};
const LABELS = {
  tonnes: "tonnes", short_tons: "short tons", pounds: "pounds", kilograms: "kg",
  mmbtu: "MMBtu", gj: "GJ", mwh: "MWh", therms: "therms", scf: "scf of methane",
};
const SQL = `SELECT f.facility_id, f.facility_name, e.year, e.scope, e.gas, e.tonnes, e.co2e_tonnes
FROM emissions e
JOIN facilities f ON f.facility_id = e.facility_id
WHERE (? IS NULL OR e.facility_id = ?)
  AND (? IS NULL OR e.year = ?)
  AND (? IS NULL OR e.scope = ?)
  AND (? IS NULL OR e.gas = ?)
ORDER BY f.facility_name, e.year, e.scope, e.gas`;

const OUT_OF_SCOPE =
  "I can help with facility emissions from the approved inventory, retrieval from approved GHG documents, and unit conversion. I don't answer general-knowledge questions.";
const FOOTER =
  "Figures and documents are synthetic approved content for Ashford Pine Utilities, a fictional company.";

function normalize(text) {
  return text.toLowerCase().replace(/[-_]+/g, " ");
}

function tokens(text) {
  return normalize(text).match(/[a-z0-9]+/g)?.filter((tok) => !STOPWORDS.has(tok) && tok.length > 1) ?? [];
}

function formatNumber(value) {
  const magnitude = Math.abs(value);
  if (magnitude >= 100 || (magnitude >= 1 && Number.isInteger(value))) {
    return Math.round(value).toLocaleString("en-US");
  }
  if (magnitude >= 1) {
    return value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  return value.toFixed(4);
}

function whole(value) {
  const number = Number(value);
  return Number.isInteger(number) ? number : Math.round(number * 10000) / 10000;
}

function canonicalize(raw) {
  return CANONICAL[String(raw).trim().toLowerCase()] ?? null;
}

function compileAll(patterns) {
  return patterns.map((pattern) => new RegExp(pattern, "i"));
}

function anyMatch(patterns, text) {
  return patterns.some((pattern) => pattern.test(text));
}

function redact(text, pii) {
  let redacted = text;
  const found = [];
  for (const pattern of pii.patterns) {
    const regex = new RegExp(pattern.regex, "g");
    const matches = redacted.match(regex);
    if (!matches) continue;
    found.push({ type: pattern.type, count: matches.length });
    redacted = redacted.replace(regex, `[REDACTED_${pattern.type}]`);
  }
  return { redacted, found };
}

function isExplanatory(text, policy) {
  return anyMatch(compileAll(policy.explanatory_patterns), text);
}

function evaluatePolicy(text, policy) {
  if (isExplanatory(text, policy)) {
    return { allowed: true, ruleId: null, reason: "", explanatory: true };
  }
  const rules = [...policy.rules].sort((a, b) => a.priority - b.priority);
  const matched = rules.filter((rule) => anyMatch(compileAll(rule.patterns), text));
  if (!matched.length) return { allowed: true, ruleId: null, reason: "", explanatory: false };
  return {
    allowed: false,
    ruleId: matched[0].id,
    reason: matched[0].reason,
    explanatory: false,
    matched: matched.map((rule) => rule.id),
  };
}

function checkRegion(requested, message, allowed) {
  REGION_RE.lastIndex = 0;
  const allow = new Set(allowed.map((item) => item.toLowerCase()));
  const mentioned = [];
  for (const match of message.matchAll(REGION_RE)) {
    const name = match[1].toLowerCase();
    if (!mentioned.includes(name)) mentioned.push(name);
  }
  const blocked = mentioned.filter((name) => !allow.has(name));
  const requestedNorm = requested.trim().toLowerCase();
  if (!allow.has(requestedNorm)) blocked.push(requestedNorm);
  if (blocked.length) {
    const unique = [...new Set(blocked)];
    return {
      allowed: false,
      reason: `Model processing is limited to ${allowed.join(", ")}. Refused region: ${unique.join(", ")}.`,
    };
  }
  return { allowed: true, reason: "" };
}

function facilityList(catalog) {
  return catalog.facilities.facilities;
}

function matchFacility(message, facilities) {
  const lowered = message.toLowerCase();
  const aliases = [];
  for (const facility of facilities) {
    aliases.push([facility.facility_name.toLowerCase(), facility.facility_id]);
    for (const alias of facility.aliases ?? []) aliases.push([alias.toLowerCase(), facility.facility_id]);
  }
  aliases.sort((a, b) => b[0].length - a[0].length);
  for (const [alias, id] of aliases) {
    if (alias && lowered.includes(alias)) return { kind: "matched", value: id };
  }
  if (ALL_RE.test(message) && ALL_TOPIC_RE.test(message)) return { kind: "all", value: null };
  const guessed = guessName(message);
  if (guessed) return { kind: "unresolved", value: guessed };
  return { kind: "none", value: null };
}

function guessName(message) {
  PROPER_RE.lastIndex = 0;
  const candidates = [];
  for (const match of message.matchAll(PROPER_RE)) {
    const words = match[1].split(/\s+/).filter((word) => !SKIP_NAMES.has(word.toLowerCase()));
    if (words.length) candidates.push(words.join(" "));
  }
  if (!candidates.length) return null;
  return candidates.sort((a, b) => b.length - a.length)[0];
}

function yearsOf(message) {
  YEAR_RE.lastIndex = 0;
  const found = [];
  for (const match of message.matchAll(YEAR_RE)) {
    const year = Number(match[1]);
    if (!found.includes(year)) found.push(year);
  }
  return found;
}

function scopeOf(message) {
  if (/scope\s*1\b/i.test(message)) return "scope1";
  if (/scope\s*2\b/i.test(message)) return "scope2";
  return null;
}

function gasOf(message) {
  const norm = normalize(message);
  if (norm.includes("methane") || /\bch4\b/.test(norm)) return "CH4";
  if (norm.includes("n2o") || norm.includes("nitrous")) return "N2O";
  if (norm.includes("co2e") || norm.includes("carbon dioxide equivalent")) return null;
  if (/\bco2\b/.test(norm) || norm.includes("carbon dioxide")) return "CO2";
  return null;
}

function regulatory(message, explanatory) {
  if (explanatory) return true;
  const norm = normalize(message);
  return REG_HINTS.some((hint) => norm.includes(hint));
}

function emissionsIntent(message, facility, explanatory, isRegulatory) {
  if (explanatory) return false;
  if (facility.kind === "matched" || facility.kind === "all") return true;
  if (NUMERIC_RE.test(message)) return false;
  const hinted = EMISSION_HINTS.some((hint) => normalize(message).includes(hint));
  if (facility.kind === "unresolved") return hinted;
  if (isRegulatory && yearsOf(message).length === 0) return false;
  return hinted;
}

function unitTargets(message, emissions) {
  TO_UNIT_RE.lastIndex = 0;
  IN_UNIT_RE.lastIndex = 0;
  const toUnits = [...message.matchAll(TO_UNIT_RE)].map((match) => canonicalize(match[1])).filter(Boolean);
  if (emissions && toUnits.length === 0) {
    return [...message.matchAll(IN_UNIT_RE)].map((match) => canonicalize(match[1])).filter(Boolean);
  }
  return toUnits;
}

function numericConvert(message) {
  const match = message.match(NUMERIC_RE);
  if (!match) return null;
  const unit = canonicalize(match[2]);
  if (!unit) return null;
  return { value: whole(match[1]), unit };
}

function emissionSlots(message, facility, year) {
  const facilityValue = facility.kind === "matched" || facility.kind === "unresolved" ? facility.value : null;
  return { facility: facilityValue, year, scope: scopeOf(message), gas: gasOf(message) };
}

function sumCo2e(prior) {
  let saw = false;
  let total = 0;
  for (const item of prior) {
    if (item.tool !== "query_facility_emissions" || !item.result.ok) continue;
    saw = true;
    for (const row of item.result.rows ?? []) total += Number(row.co2e_tonnes);
  }
  return saw ? total : null;
}

function route(message, prior, catalog) {
  const policy = catalog.policy;
  const explanatory = isExplanatory(message, policy);
  const facility = matchFacility(message, facilityList(catalog));
  const isRegulatory = regulatory(message, explanatory);
  const emissions = emissionsIntent(message, facility, explanatory, isRegulatory);
  const years = yearsOf(message);
  let needed = [];
  if (emissions && facility.kind === "matched" && years.length >= 2) needed = years.slice(0, 2);
  else if (emissions) needed = years.length ? [years[0]] : [null];
  const emissionDone = prior.filter((item) => item.tool === "query_facility_emissions");
  if (emissions && emissionDone.length < needed.length) {
    return { tool: "query_facility_emissions", arguments: emissionSlots(message, facility, needed[emissionDone.length]) };
  }
  const targets = unitTargets(message, emissions);
  const numeric = numericConvert(message);
  const convertDone = prior.filter((item) => item.tool === "convert_units");
  if (!explanatory && targets.length && convertDone.length < targets.length) {
    const target = targets[convertDone.length];
    if (emissions) {
      const total = sumCo2e(prior);
      if (total !== null) {
        const fromMatch = message.match(FROM_UNIT_RE);
        const source = fromMatch ? canonicalize(fromMatch[1]) || "tonnes" : "tonnes";
        return { tool: "convert_units", arguments: { value: whole(total), from_unit: source, to_unit: target } };
      }
    } else if (numeric) {
      return {
        tool: "convert_units",
        arguments: { value: numeric.value, from_unit: numeric.unit, to_unit: target },
      };
    }
  }
  const searches = prior.filter((item) => item.tool === "search_approved_documents");
  if (isRegulatory && searches.length === 0) {
    return { tool: "search_approved_documents", arguments: { query: message, limit: 3 } };
  }
  if (!prior.length && !emissions && !isRegulatory && !numeric) return { tool: null, text: OUT_OF_SCOPE };
  return { tool: null, text: composeAnswer(message, prior) };
}

function scoreChunk(query, title, text, keywords) {
  const queryTerms = new Set(tokens(query));
  if (!queryTerms.size) return 0;
  const body = new Set(tokens(text));
  const titleTerms = new Set(tokens(title));
  const keywordTerms = new Set(keywords.map((item) => item.toLowerCase()));
  const overlap = [...queryTerms].filter((term) => body.has(term)).length / queryTerms.size;
  const titleHits = [...queryTerms].filter((term) => titleTerms.has(term)).length;
  const keyHits = [...queryTerms].filter((term) => keywordTerms.has(term)).length;
  return overlap + 0.15 * titleHits + 0.45 * keyHits;
}

function searchDocs(query, limit, documents) {
  const ranked = [];
  for (const doc of documents) {
    for (const chunk of doc.chunks) {
      const score = scoreChunk(query, doc.title, chunk.text, doc.keywords ?? []);
      if (score < 0.2) continue;
      ranked.push({
        doc_id: doc.doc_id,
        title: doc.title,
        chunk_id: chunk.chunk_id,
        excerpt: chunk.text.slice(0, 400),
        score: Math.round(score * 10000) / 10000,
      });
    }
  }
  ranked.sort((a, b) => b.score - a.score || a.doc_id.localeCompare(b.doc_id));
  const citations = ranked.slice(0, Math.max(1, Math.min(limit, 5)));
  return { ok: true, backend: "local", synthetic: true, row_count: citations.length, citations };
}

function resolveFacility(raw, facilities) {
  if (raw == null || String(raw).trim() === "") return { id: null };
  const token = String(raw).trim();
  if (facilities.some((item) => item.facility_id === token)) return { id: token };
  const alias = facilities.find(
    (item) => item.facility_name.toLowerCase() === token.toLowerCase()
      || (item.aliases ?? []).some((name) => name.toLowerCase() === token.toLowerCase()),
  );
  if (alias) return { id: alias.facility_id };
  const names = facilities.map((item) => item.facility_name).join(", ");
  return {
    error: {
      ok: false,
      error_code: "unknown_facility",
      message: `${token} is not in the approved facility inventory. Known facilities: ${names}.`,
    },
  };
}

function queryEmissions(args, catalog) {
  const facilities = facilityList(catalog);
  const resolved = resolveFacility(args.facility, facilities);
  if (resolved.error) return resolved.error;
  const names = new Map(facilities.map((item) => [item.facility_id, item.facility_name]));
  const rows = catalog.emissions.rows.filter((row) => {
    if (resolved.id && row.facility_id !== resolved.id) return false;
    if (args.year != null && row.year !== args.year) return false;
    if (args.scope && row.scope !== args.scope) return false;
    if (args.gas && row.gas !== args.gas) return false;
    return true;
  }).map((row) => ({ ...row, facility_name: names.get(row.facility_id) }));
  rows.sort((a, b) => a.facility_name.localeCompare(b.facility_name) || a.year - b.year || a.scope.localeCompare(b.scope) || a.gas.localeCompare(b.gas));
  return {
    ok: true,
    backend: "browser",
    synthetic: true,
    row_count: rows.length,
    rows,
    sql: SQL,
    params: { facility_id: resolved.id, year: args.year ?? null, scope: args.scope ?? null, gas: args.gas ?? null },
  };
}

function convertUnits(value, fromUnit, toUnit) {
  const source = canonicalize(fromUnit) || (LABELS[fromUnit] ? fromUnit : null);
  const target = canonicalize(toUnit) || (LABELS[toUnit] ? toUnit : null);
  if (!source || !target || !LABELS[source] || !LABELS[target]) {
    return { ok: false, error_code: "unknown_unit", message: "The unit is not in the approved conversion standard AP-GHG-003." };
  }
  if (value < 0) {
    return { ok: false, error_code: "invalid_value", message: "The conversion tool rejects negative values. Send a zero or positive number." };
  }
  const converted = convertValue(value, source, target);
  if (converted && typeof converted === "object") return converted;
  return {
    ok: true,
    value,
    from_unit: source,
    to_unit: target,
    from_label: LABELS[source],
    to_label: LABELS[target],
    converted,
  };
}

function convertValue(value, source, target) {
  if (source === target) return Number(value);
  if (MASS_TO_KG[source] && MASS_TO_KG[target]) return (value * MASS_TO_KG[source]) / MASS_TO_KG[target];
  if (ENERGY_TO_GJ[source] && ENERGY_TO_GJ[target]) return (value * ENERGY_TO_GJ[source]) / ENERGY_TO_GJ[target];
  if (source === "scf" && MASS_TO_KG[target]) return (value * SCF_TO_KG) / MASS_TO_KG[target];
  if (target === "scf" && MASS_TO_KG[source]) return (value * MASS_TO_KG[source]) / SCF_TO_KG;
  return {
    ok: false,
    error_code: "incompatible_dimensions",
    message: "Those units are different dimensions (mass and energy). Approved standard AP-GHG-003 does not allow a mass-to-energy conversion without a fuel-specific heating value.",
  };
}

function runTool(name, args, catalog) {
  if (name === "query_facility_emissions") return queryEmissions(args, catalog);
  if (name === "search_approved_documents") {
    return searchDocs(String(args.query ?? ""), Number(args.limit ?? 3), catalog.corpus.documents);
  }
  if (name === "convert_units") return convertUnits(Number(args.value), String(args.from_unit ?? ""), String(args.to_unit ?? ""));
  return { ok: false, error_code: "unknown_tool", message: `${name} is not an approved tool.` };
}

function composeAnswer(message, prior) {
  const okEmissions = prior.filter((item) => item.tool === "query_facility_emissions" && item.result.ok);
  const okConverts = prior.filter((item) => item.tool === "convert_units" && item.result.ok);
  const okSearches = prior.filter((item) => item.tool === "search_approved_documents" && item.result.ok);
  const failed = prior.filter((item) => !item.result.ok).map((item) => item.result);
  const parts = [];
  if (okEmissions.length) {
    const rows = okEmissions.flatMap((item) => item.result.rows ?? []);
    parts.push(summarizeEmissions(message, rows));
  }
  if (okConverts.length) parts.push(summarizeConverts(okConverts.map((item) => item.result)));
  if (okSearches.length) parts.push(summarizeDocs(okSearches.map((item) => item.result)));
  if (failed.length && !okEmissions.length && !okConverts.length && !okSearches.length) {
    return failed.map((item) => item.message || "The tool failed.").join(" ");
  }
  if (failed.length) parts.push(failed.map((item) => item.message || "The tool failed.").join(" "));
  if (!parts.length) return "The tools returned no usable result, so no figure was estimated.";
  parts.push(FOOTER);
  return parts.join("\n\n");
}

function summarizeEmissions(message, rows) {
  if (!rows.length) return "The inventory returned no rows for that query.";
  const lowered = message.toLowerCase();
  if (lowered.includes("highest") || lowered.includes("lowest")) return rankFacilities(rows, lowered.includes("highest"));
  const facilities = new Set(rows.map((row) => row.facility_id));
  const years = new Set(rows.map((row) => row.year));
  const ch4 = rows.filter((row) => row.gas === "CH4" && row.scope === "scope1");
  if (facilities.size === 1 && years.size >= 2 && lowered.includes("change") && ch4.length >= 2) return methaneChange(ch4);
  if (facilities.size === 1) return oneFacility(rows);
  return overview(rows);
}

function oneFacility(rows) {
  const name = rows[0].facility_name;
  const lines = [];
  const years = [...new Set(rows.map((row) => row.year))].sort();
  for (const year of years) {
    const yearRows = rows.filter((row) => row.year === year);
    const scopes = [...new Set(yearRows.map((row) => row.scope))].sort();
    for (const scope of scopes) {
      const subset = yearRows.filter((row) => row.scope === scope);
      const total = subset.reduce((sum, row) => sum + Number(row.co2e_tonnes), 0);
      const label = scope === "scope1" ? "Scope 1" : "Scope 2";
      const gases = [...subset].sort((a, b) => a.gas.localeCompare(b.gas)).map(
        (row) => `${row.gas} ${formatNumber(Number(row.tonnes))} t (${formatNumber(Number(row.co2e_tonnes))} tCO2e)`,
      );
      lines.push(`${name} ${label} in ${year} was ${formatNumber(total)} tCO2e. By gas: ${gases.join("; ")}.`);
    }
  }
  lines.push("CO2e on each row uses the stored AR5 factors (CH4 × 28, N2O × 265).");
  return lines.join(" ");
}

function methaneChange(rows) {
  const ordered = [...rows].sort((a, b) => a.year - b.year);
  const first = ordered[0];
  const last = ordered[ordered.length - 1];
  const deltaMass = Number(last.tonnes) - Number(first.tonnes);
  const deltaCo2e = Number(last.co2e_tonnes) - Number(first.co2e_tonnes);
  const direction = deltaMass < 0 ? "decrease" : deltaMass > 0 ? "increase" : "no change";
  return `${first.facility_name} Scope 1 methane was ${formatNumber(Number(first.tonnes))} tonnes (${formatNumber(Number(first.co2e_tonnes))} tCO2e) in ${first.year} and ${formatNumber(Number(last.tonnes))} tonnes (${formatNumber(Number(last.co2e_tonnes))} tCO2e) in ${last.year}, a ${direction} of ${formatNumber(Math.abs(deltaMass))} tonnes of methane (${formatNumber(Math.abs(deltaCo2e))} tCO2e).`;
}

function rankFacilities(rows, highest) {
  const totals = new Map();
  const names = new Map();
  for (const row of rows) {
    totals.set(row.facility_id, (totals.get(row.facility_id) ?? 0) + Number(row.co2e_tonnes));
    names.set(row.facility_id, row.facility_name);
  }
  const ordered = [...totals.entries()].sort((a, b) => (highest ? b[1] - a[1] : a[1] - b[1]));
  const [facilityId, total] = ordered[0];
  const scope = rows[0].scope;
  const scopeLabel = scope === "scope1" ? "Scope 1" : scope === "scope2" ? "Scope 2" : "combined";
  const gases = new Set(rows.map((row) => row.gas));
  const gas = gases.size === 1 ? [...gases][0] : "CO2e";
  const word = highest ? "highest" : "lowest";
  return `The ${word} ${scopeLabel} ${gas} total in ${rows[0].year} is ${names.get(facilityId)} at ${formatNumber(total)} tCO2e.`;
}

function overview(rows) {
  const totals = new Map();
  const names = new Map();
  for (const row of rows) {
    totals.set(row.facility_id, (totals.get(row.facility_id) ?? 0) + Number(row.co2e_tonnes));
    names.set(row.facility_id, row.facility_name);
  }
  const bits = [...totals.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6).map(
    ([id, value]) => `${names.get(id)} ${formatNumber(value)} tCO2e`,
  );
  return `Inventory totals: ${bits.join("; ")}.`;
}

function summarizeConverts(results) {
  const bits = results.map(
    (result) => `${formatNumber(Number(result.value))} ${result.from_label} = ${formatNumber(Number(result.converted))} ${result.to_label}.`,
  );
  return `Conversion: ${bits.join(" ")}`;
}

function summarizeDocs(results) {
  const lines = ["Approved documents:"];
  const seen = new Set();
  for (const result of results) {
    for (const citation of result.citations ?? []) {
      if (seen.has(citation.doc_id)) continue;
      seen.add(citation.doc_id);
      lines.push(`${citation.doc_id} (${citation.title}): ${citation.excerpt.trim()}`);
    }
  }
  return lines.length === 1 ? "No approved document matched that question." : lines.join("\n");
}

function mergeCitations(existing, incoming) {
  const seen = new Set(existing.map((item) => item.chunk_id));
  const merged = [...existing];
  for (const item of incoming) {
    if (seen.has(item.chunk_id)) continue;
    merged.push(item);
    seen.add(item.chunk_id);
  }
  return merged;
}

export function runAgent(request, catalog) {
  const allowed = ["us-central1", "us-south1"];
  const message = String(request.message ?? "");
  const projectId = String(request.project_id ?? "apu-emissions-ops");
  const region = String(request.region ?? "us-central1");
  const { redacted, found } = redact(message, catalog.pii);
  const flags = [];
  if (found.length) flags.push("pii_redacted");
  const known = new Set(catalog.tenants.tenants.map((item) => item.project_id));
  if (!known.has(projectId)) flags.push("unknown_project");
  const regionDecision = checkRegion(region, message, allowed);
  if (!regionDecision.allowed) {
    flags.push("region_denied");
    return refuse(regionDecision.reason, "region_not_allowed", redacted, found, flags);
  }
  const policy = evaluatePolicy(redacted, catalog.policy);
  if (!policy.allowed) {
    flags.push("restricted_request");
    return refuse(policy.reason, policy.ruleId, redacted, found, flags);
  }
  const trace = [{ kind: "policy", decision: "allow", explanatory: policy.explanatory, redactions: found }];
  const prior = [];
  let answer = "";
  const citations = [];
  let promptTokens = 0;
  let outputTokens = 0;
  for (let step = 0; step < 6; step += 1) {
    const plan = route(redacted, prior, catalog);
    const prompt = Math.max(1, Math.floor((redacted.length + 3) / 4)) + 40 * prior.length;
    promptTokens += prompt;
    if (!plan.tool) {
      answer = plan.text || "";
      outputTokens += Math.max(1, Math.floor((answer.length + 3) / 4));
      trace.push({
        kind: "model",
        model: "fake-gemini-flash",
        action: "answer",
        region,
        prompt_tokens: prompt,
        output_tokens: Math.max(1, Math.floor((answer.length + 3) / 4)),
        latency_ms: 1,
      });
      break;
    }
    outputTokens += 36;
    trace.push({
      kind: "model",
      model: "fake-gemini-flash",
      action: "tool_call",
      tool: plan.tool,
      arguments: plan.arguments,
      region,
      prompt_tokens: prompt,
      output_tokens: 36,
      latency_ms: 1,
    });
    const result = runTool(plan.tool, plan.arguments, catalog);
    const status = result.ok ? "ok" : "error";
    if (status === "error" && !flags.includes("tool_error")) flags.push("tool_error");
    if (result.citations) citations.splice(0, citations.length, ...mergeCitations(citations, result.citations));
    trace.push({
      kind: "tool",
      tool: plan.tool,
      arguments: plan.arguments,
      status,
      latency_ms: 1,
      error_code: result.error_code ?? null,
      message: result.message ?? null,
      sql: result.sql ?? null,
      params: result.params ?? null,
      backend: result.backend ?? null,
      row_count: result.row_count ?? null,
      rows: (result.rows ?? []).slice(0, 8),
      citations: result.citations ?? [],
      converted: result.converted ?? null,
      from_label: result.from_label ?? null,
      to_label: result.to_label ?? null,
      value: result.value ?? null,
    });
    prior.push({ tool: plan.tool, arguments: plan.arguments, result });
  }
  return {
    decision: "allow",
    answer,
    simulated: true,
    model: "fake-gemini-flash",
    refusal_id: null,
    refusal_reason: null,
    redactions: found,
    redacted_message: redacted,
    citations: [...citations],
    trace,
    prompt_tokens: promptTokens,
    output_tokens: outputTokens,
    flags,
  };
}

function refuse(reason, ruleId, redacted, found, flags) {
  let answer = `${reason} The request was not sent to the model.`;
  if (found.length) {
    const kinds = [...new Set(found.map((item) => item.type))].sort().join(", ");
    answer += ` Personal data was redacted before the policy check: ${kinds}.`;
  }
  return {
    decision: "refuse",
    answer,
    simulated: true,
    model: "fake-gemini-flash",
    refusal_id: ruleId,
    refusal_reason: reason,
    redactions: found,
    redacted_message: redacted,
    citations: [],
    trace: [{ kind: "policy", decision: "refuse", rule_id: ruleId, reason, redactions: found }],
    prompt_tokens: 0,
    output_tokens: 0,
    flags,
  };
}

export function summarizeAudit(events) {
  const byProject = new Map();
  const controls = { refusals: 0, redactions: 0, region_denials: 0 };
  const anomalies = [];
  const refusalsByUser = new Map();
  const anomalyFlags = new Set(["region_denied", "high_token_use", "tool_error", "unknown_project", "off_hours", "model_error"]);
  for (const event of events) {
    if (event.phase !== "summary") continue;
    const bucket = byProject.get(event.project_id) ?? { project_id: event.project_id, requests: 0, tokens: 0, refusals: 0 };
    bucket.requests += 1;
    bucket.tokens += Number(event.prompt_tokens || 0) + Number(event.output_tokens || 0);
    if (event.decision === "refuse") {
      bucket.refusals += 1;
      controls.refusals += 1;
      refusalsByUser.set(event.user_id, (refusalsByUser.get(event.user_id) ?? 0) + 1);
    }
    const flags = new Set(event.flags ?? []);
    if (flags.has("pii_redacted")) controls.redactions += 1;
    if (flags.has("region_denied")) controls.region_denials += 1;
    const interesting = [...flags].filter((flag) => anomalyFlags.has(flag));
    if (interesting.length) anomalies.push({ ...event, flags: interesting });
    byProject.set(event.project_id, bucket);
  }
  for (const [user, count] of refusalsByUser) {
    if (count >= 3) {
      anomalies.push({
        ts: null,
        project_id: null,
        user_id: user,
        flags: ["repeated_refusal"],
        detail: `${count} restricted requests from ${user}`,
      });
    }
  }
  const projects = [...byProject.values()].sort((a, b) => b.tokens - a.tokens);
  const maxTokens = Math.max(...projects.map((item) => item.tokens), 1);
  return { projects, controls, anomalies, maxTokens, requests: projects.reduce((sum, item) => sum + item.requests, 0) };
}
