# Note save acknowledgement recovery · #234 · 2026-11-28

## Diagnosis and scope

The earlier simulator incident showed a first-save error and successful manual retry. Its original exception/status was not captured; transport timeout versus post-save local cleanup cannot retrospectively be established. Do not describe its exact cause as proven.

Fresh production synthetic-account direct saves passed in 43–81ms, native raw RPC saves in 31–134ms; the actual editor-to-save flow passed first try in 387ms with temporary stage instrumentation. No deterministic server/SQL first-insert failure reproduced.

A separate confirmed defect: a transport failure was immediately surfaced even when the server had committed, requiring a person to manually repeat an idempotent operation. Fault injection reproduced this ambiguity and verifies the fix below.

## Change

Freeze payload and operation ID once. On transport/status 0 or HTTP 5xx only, read the initiating record's last operation/payload and current revision under the same RLS client. Exact operation AND canonical JSON payload match is required for success. A missing, different-operation or different-payload receipt never establishes success.

If not confirmed, retry once with the exact operation/payload/revision. Keep the overall 20-second request budget: each POST gets at most 45%, each receipt query at most 5% capped at 1 second, additionally bounded by the shared deadline. No new IDs, unbounded polling or unconditional retries. Validation/permission/revision conflicts surface without fallback. Offline failure keeps the existing persisted draft and manual retry.

## Evidence

Actual iOS 27.2/iPhone 17 Pro native Debug runtime using latest Metro JS and isolated production Supabase account. Temporary native harness used the production repository and RLS client, with injected native-fetch faults, not fabricated server results. [Measurements](native-results.json):

- Normal: 98ms, one POST, exact note persisted.
- Drop response only after actual server 200: 116ms, one POST, one receipt read, recovered without a second POST.
- Throw before first POST reaches server: 98ms, two attempts, one receipt read, exact note persisted.

These injected faults prove recovery, not the root transport cause of the earlier uninstrumented incident. Does not eliminate all offline/server failures. No server migration or AI call involved. Android/Release/physical-device QA not rerun.

Tests exercise response loss, missing/foreign/changed receipt, same-payload retry, 400/403/409 immediate rejection, stalled response deadlines and later manual recovery. Temporary auth harness/instrumentation excluded from commit; disposable account removed after verification.
