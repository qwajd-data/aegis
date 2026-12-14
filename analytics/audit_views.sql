-- Looker Studio views for the Cloud Logging → BigQuery audit sink.
-- Run after the first audited request has created the sink table.
-- The default Cloud Run stdout export table is run_googleapis_com_stdout
-- when the sink filter matches jsonPayload.event_type = "aegis.audit".
-- If your table name differs, replace it below.
--
-- These statements assume jsonPayload was loaded as a STRUCT, which is what
-- the BigQuery log sink creates for consistent JSON fields. Tokens below are
-- summed on phase = "model" so tool rows are not double-counted.

CREATE OR REPLACE VIEW `aegis_audit.v_model_usage_by_project` AS
SELECT
  DATE(timestamp, "America/Chicago") AS usage_date,
  jsonPayload.project_id AS project_id,
  jsonPayload.model AS model,
  COUNT(*) AS model_calls,
  SUM(IFNULL(CAST(jsonPayload.prompt_tokens AS INT64), 0)) AS prompt_tokens,
  SUM(IFNULL(CAST(jsonPayload.output_tokens AS INT64), 0)) AS output_tokens
FROM `aegis_audit.run_googleapis_com_stdout`
WHERE jsonPayload.event_type = "aegis.audit"
  AND jsonPayload.phase = "model"
GROUP BY usage_date, project_id, model;

CREATE OR REPLACE VIEW `aegis_audit.v_requests` AS
SELECT
  timestamp,
  jsonPayload.request_id AS request_id,
  jsonPayload.project_id AS project_id,
  jsonPayload.user_id AS user_id,
  jsonPayload.region AS region,
  jsonPayload.decision AS decision,
  jsonPayload.model AS model,
  jsonPayload.tool AS tool,
  jsonPayload.tool_status AS tool_status,
  IFNULL(CAST(jsonPayload.prompt_tokens AS INT64), 0)
    + IFNULL(CAST(jsonPayload.output_tokens AS INT64), 0) AS tokens,
  jsonPayload.latency_ms AS latency_ms,
  TO_JSON_STRING(jsonPayload.flags) AS flags
FROM `aegis_audit.run_googleapis_com_stdout`
WHERE jsonPayload.event_type = "aegis.audit"
  AND jsonPayload.phase = "summary";

CREATE OR REPLACE VIEW `aegis_audit.v_anomalies` AS
SELECT *
FROM `aegis_audit.v_requests`
WHERE REGEXP_CONTAINS(
  flags,
  r"region_denied|high_token_use|tool_error|unknown_project|off_hours|model_error|repeated_refusal"
)
   OR decision = "refuse";
