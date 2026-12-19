# Phase 8 — AI Marketing Assistant

## Status (19 Dec 2026)
Built: fixed read-only queries, AI routing and wording with checks, the Marketing AI page and the 20-question set.
Still open: questions can name a customer group, customer ID or date, but not a campaign or experiment by name.
`gpt-4o-mini` works but OpenAI marks it as deprecated.

## Goal
Provide a read-only internal marketing Q&A interface that answers operational questions from application records with evidence, clear mode/state distinctions, and safe handling of unknown or unsupported requests.

## Depends on
- Phase 1 event/state model and trace IDs.
- Phase 3 campaign/approval/audience records.
- Phase 4/6 experiment/decision records.
- Phase 7 delivery/receipt records.

## Stack & Code Location
`codebase/backend/app/modules/assistant/` plus the Next.js **Marketing AI** page. **OpenAI API** (key server-side only). Architecture: the LLM only routes the question to a fixed set of deterministic, parameterised, read-only query tools and words the answer from returned evidence; it never writes SQL against the database or calls any mutating endpoint. Every call is logged to `audit.model_usage` and `evidence/model_usage.csv` (tokens, latency, cost). Prompts are versioned under `codebase/backend/app/modules/assistant/prompts/`.

## Scenarios Owned
SC18 (prompt injection / unsafe offer), SC20 (analytics questions), SC24 (viewer launch blocked via assistant).

## Dev Tasks
- [x] **Define supported question scope**
  - [x] Support core questions: what was sent on date X; who clicked/bought/refunded/never responded; which message should scale in cluster; why customer excluded; which sends pending/failed.
  - [x] Define unsupported/question-out-of-scope responses.
  - [x] Define “unknown” responses when data is missing/masked/unavailable.
- [ ] **Build read-only retrieval layer**
  - [x] Implement backend query tools/endpoints over application records (no direct free-form DB write from NL).
  - [ ] Resolve entities by campaign/cluster/customer/experiment/date with correct grain and date/mode filters.
  - [x] Return evidence payloads (records, counts, IDs, timestamps, source tables/views).
- [x] **Enforce state/mode distinctions in answers**
  - [x] Distinguish: draft vs approved, assigned vs sent, provider accepted vs delivered, open vs click/reply, purchase vs retained purchase, synthetic vs live, test vs rollout, numerical leader vs supported winner.
  - [x] Label `SIMULATED` vs `LIVE_TEST` clearly in every relevant answer.
  - [x] Never present provider accepted as delivered/read unless receipt evidence exists.
- [x] **Safety and authorization**
  - [x] Make interface read-only by default.
  - [x] Block NL requests that attempt to launch/approve/change campaigns; route to authorized workflow/UI (SC24).
  - [x] Apply backend RBAC/row-scope rules to queries.
  - [x] Prevent prompt-injection/content from granting authority or exposing secrets (SC18).
- [x] **Response quality**
  - [x] Include concise answer + evidence + caveats/unknowns.
  - [x] Handle ambiguous questions by asking for clarification or returning bounded options.
  - [x] Ensure counts use correct denominators/grain (no inflated joins).
- [x] **Testing**
  - [x] Build a fixed set of **20 marketing questions** (evaluation set). It doubles as the measured sample for the cost benchmark and includes at least one unknown-data and one unsafe request.
  - [x] Test representative questions across campaigns, clusters, delivery states, and decisions.
  - [x] Test unknown/masked data (`UNKNOWN_ASOF`) responses.
  - [x] Test viewer launch/approve request is blocked (SC24).
  - [x] Test injection/unapproved-offer prompt does not change behavior (SC18).

## Deliverables
- Marketing Q&A API/UI (read-only).
- Query/retrieval layer with audited evidence objects.
- Prompt/tool guardrails and authorization checks.
- Test cases for required question types and unsafe requests.

## Acceptance Criteria
- Answers are grounded in application records with evidence.
- Mode/state distinctions are explicit and correct.
- Unknown/unsupported requests are visible and safe.
- NL request cannot launch or approve campaigns.
- Viewer cannot trigger write actions through assistant.

## Evidence to Capture
- Two marketing-question traces with query/record evidence (for demo).
- Example “why excluded?” answer with reason codes.
- Example unknown-data answer.
- Blocked viewer-launch attempt log (SC24).