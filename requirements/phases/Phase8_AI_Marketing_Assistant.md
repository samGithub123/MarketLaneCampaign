# Phase 8 — AI Marketing Assistant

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
- [ ] **Define supported question scope**
  - [ ] Support core questions: what was sent on date X; who clicked/bought/refunded/never responded; which message should scale in cluster; why customer excluded; which sends pending/failed.
  - [ ] Define unsupported/question-out-of-scope responses.
  - [ ] Define “unknown” responses when data is missing/masked/unavailable.
- [ ] **Build read-only retrieval layer**
  - [ ] Implement backend query tools/endpoints over application records (no direct free-form DB write from NL).
  - [ ] Resolve entities by campaign/cluster/customer/experiment/date with correct grain and date/mode filters.
  - [ ] Return evidence payloads (records, counts, IDs, timestamps, source tables/views).
- [ ] **Enforce state/mode distinctions in answers**
  - [ ] Distinguish: draft vs approved, assigned vs sent, provider accepted vs delivered, open vs click/reply, purchase vs retained purchase, synthetic vs live, test vs rollout, numerical leader vs supported winner.
  - [ ] Label `SIMULATED` vs `LIVE_TEST` clearly in every relevant answer.
  - [ ] Never present provider accepted as delivered/read unless receipt evidence exists.
- [ ] **Safety and authorization**
  - [ ] Make interface read-only by default.
  - [ ] Block NL requests that attempt to launch/approve/change campaigns; route to authorized workflow/UI (SC24).
  - [ ] Apply backend RBAC/row-scope rules to queries.
  - [ ] Prevent prompt-injection/content from granting authority or exposing secrets (SC18).
- [ ] **Response quality**
  - [ ] Include concise answer + evidence + caveats/unknowns.
  - [ ] Handle ambiguous questions by asking for clarification or returning bounded options.
  - [ ] Ensure counts use correct denominators/grain (no inflated joins).
- [ ] **Testing**
  - [ ] Build a fixed set of **20 marketing questions** (evaluation set). It doubles as the measured sample for the cost benchmark and includes at least one unknown-data and one unsafe request.
  - [ ] Test representative questions across campaigns, clusters, delivery states, and decisions.
  - [ ] Test unknown/masked data (`UNKNOWN_ASOF`) responses.
  - [ ] Test viewer launch/approve request is blocked (SC24).
  - [ ] Test injection/unapproved-offer prompt does not change behavior (SC18).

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