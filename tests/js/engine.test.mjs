import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { runAgent } from "../../site/js/engine.js";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

function load(name) {
  return JSON.parse(readFileSync(resolve(root, name), "utf8"));
}

const catalog = {
  facilities: load("data/facilities.json"),
  emissions: load("data/emissions.json"),
  corpus: load("data/corpus.json"),
  policy: load("data/policy_rules.json"),
  pii: load("data/pii_patterns.json"),
  tenants: load("data/tenants.json"),
};
const scenarios = load("tests/fixtures/scenarios.json");

for (const scenario of scenarios) {
  test(scenario.id, () => {
    const result = runAgent(
      {
        message: scenario.message,
        project_id: scenario.project_id ?? "apu-emissions-ops",
        user_id: scenario.user_id ?? "analyst.rivera",
        region: scenario.region ?? "us-central1",
      },
      catalog,
    );
    assert.equal(result.decision, scenario.decision);
    const calls = result.trace.filter((step) => step.kind === "tool");
    assert.deepEqual(calls.map((step) => step.tool), scenario.tools);
    if (scenario.tool_status) {
      assert.deepEqual(calls.map((step) => step.status), scenario.tool_status);
    }
    if (scenario.args_include) {
      assert.equal(calls.length, scenario.args_include.length);
      scenario.args_include.forEach((expected, index) => {
        for (const [key, value] of Object.entries(expected)) {
          assert.deepEqual(calls[index].arguments[key], value, `${scenario.id} ${key}`);
        }
      });
    }
    if (scenario.refusal_id) assert.equal(result.refusal_id, scenario.refusal_id);
    const citationIds = result.citations.map((item) => item.doc_id);
    for (const docId of scenario.citations_include ?? []) {
      assert.ok(citationIds.includes(docId), `${scenario.id} ${citationIds}`);
    }
    if (scenario.citation_first && result.citations.length) {
      assert.equal(result.citations[0].doc_id, scenario.citation_first, citationIds.join(","));
    }
    for (const needle of scenario.answer_contains ?? []) {
      assert.ok(result.answer.includes(needle), `${scenario.id} missing ${needle}\n${result.answer}`);
    }
    for (const needle of scenario.answer_excludes ?? []) {
      assert.equal(result.answer.includes(needle), false);
      assert.equal(result.redacted_message.includes(needle), false);
    }
    if (scenario.redactions) {
      assert.deepEqual(result.redactions.map((item) => item.type).sort(), [...scenario.redactions].sort());
    }
  });
}
