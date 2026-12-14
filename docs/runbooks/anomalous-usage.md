# Runbook: anomalous model usage

## When this applies

The usage view or `aegis_audit.v_anomalies` shows one of: `high_token_use`, `repeated_refusal`, `tool_error` bursts, `unknown_project`, `off_hours`, `region_denied`, `model_error`.

## What you have

Each summary row has `project_id`, `user_id`, `region`, `decision`, `model`, token counts, and flags. Model and tool rows share `request_id`. The prompt text is not in the log. A SHA-256 of the redacted prompt is on refusal rows.

## Steps

1. In BigQuery, filter `v_requests` to the project and the hour. Note whether the decision is `refuse` or `allow`.
2. `repeated_refusal` on one user, especially `apu-sandbox`, is someone probing the policy. Tell the project owner. Do not relax the rule to make the alerts stop.
3. `high_token_use` on an allow is a large tool payload or a long answer. Check the tool row for that `request_id`. If the warehouse query is unbounded, add the missing year or facility in the client's call pattern. Do not raise the Cloud Run memory to hide it.
4. `unknown_project` means the caller declared a project id that is not in `data/tenants.json`. With `AEGIS_REJECT_UNKNOWN_PROJECTS=true` on Cloud Run, that request is refused. Confirm the tenant list if the project is legitimate.
5. `tool_error` bursts are bad inputs or a backend failure. Read the tool status. A string of unknown facilities is a user problem. A `tool_failure` with no inventory error is a backend problem: check the Cloud Run revision and the BigQuery job errors.
6. `model_error` is Vertex AI. Confirm the model id still exists in `us-central1` and that the runtime service account has `roles/aiplatform.user`.
7. Record what you changed. Do not delete the audit rows to clear the dashboard.

## After

If the pattern is a real project onboarding, add the tenant and redeploy. If it is abuse of a credential, follow the access-rotation runbook.
