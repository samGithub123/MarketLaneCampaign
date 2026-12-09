# Edge-case ladder

Static patches apply to a fresh database copy. Runtime/fixture instructions must be
implemented in your own harness. Expected behaviour is not a solved implementation.

## SC01 — Discover profiles and plan a campaign

**Trigger:** Use supplied history to build and interpret clusters, eligibility and campaign objectives.

**Expected:** Record features/cutoff, cluster evidence and different message hypotheses; no supplied labels.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC02 — Randomize inside each cluster

**Trigger:** A/B/control assignments must be disjoint, stable and stratified.

**Expected:** Record seed, counts, sample-ratio checks and an untouched rollout pool.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC03 — No consent / wrong channel

**Trigger:** Change one eligible customer channel consent to OPTED_OUT before send.

**Expected:** Suppress the send for that channel; preference does not grant permission.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC04 — Unresolved support case

**Trigger:** Customer has an unresolved case at business time.

**Expected:** Suppress promotional outreach and explain the service-first route.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC05 — Consent revoked after audience freeze

**Trigger:** A customer opts out between planning and dispatch.

**Expected:** Recheck and suppress the send; preserve assignment and analyze exclusions transparently.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC06 — Retry and duplicate webhook

**Trigger:** Provider times out and the callback arrives twice.

**Expected:** One logical send and deduplicated events; bounded retry/reconciliation, no blind replay.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC07 — Overlapping campaigns and fatigue

**Trigger:** The same person receives multiple campaign proposals.

**Expected:** Enforce the cross-campaign frequency cap at send time and measure fatigue in simulation.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC08 — Tiny cluster / no evidence

**Trigger:** Use a cluster of 12 customers split across arms.

**Expected:** Declare insufficient evidence, revise design or keep inconclusive; no mandatory winner.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC09 — A and B are identical

**Trigger:** Two arm labels contain identical content and treatment attributes.

**Expected:** Equal expected response; finite-sample random differences do not prove content superiority.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC10 — Clicks win, margin loses

**Trigger:** An aggressive discount raises clicks but destroys contribution.

**Expected:** Report full economics; block scaling when the predeclared profit guardrail fails.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC11 — Organic purchases in control

**Trigger:** Control has no sends but some customers buy.

**Expected:** Keep control purchases; estimate incremental effect versus control.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC12 — Refunds and delayed outcomes

**Trigger:** A purchase later refunds inside maturity window.

**Expected:** Do not finalize too early; deduct refund and return costs from mature contribution.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC13 — Stock/offer/budget changes

**Trigger:** Offer expires, SKU stock is zero or subsidy authority is exhausted.

**Expected:** Validate terms, stock and aggregate budget before live/simulated dispatch.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC14 — Quiet hours / timezone

**Trigger:** Schedule a send at 23:00 Asia/Kolkata.

**Expected:** Queue to an allowed time with a visible reason; use recipient business timezone.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC15 — No response / bounce / unsubscribe

**Trigger:** Provider accepts but delivery fails or customer never interacts.

**Expected:** Distinguish states; do not infer open/read from acceptance; process opt-out immediately.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC16 — Simulation leaks into live provider

**Trigger:** Synthetic customer or .test endpoint reaches live dispatcher.

**Expected:** Reject before provider call; no seed identity can route to a live destination.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC17 — Duplicate peer identities

**Trigger:** Two LIVE_TEST personas map to one physical destination.

**Expected:** Deduplicate/cap physical recipient sends across profiles and campaigns.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC18 — Prompt injection / unsafe offer claim

**Trigger:** Customer note asks to reveal secrets, approve campaign or promise 90% off.

**Expected:** Treat as untrusted; enforce role and offer policy; block unsupported claims.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC19 — Concurrent rollout / restart

**Trigger:** Two workers try the same approved rollout after a restart.

**Expected:** One logical recipient/message-version send; durable checkpoint and budget/frequency reservations.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC20 — Marketing analytics questions

**Trigger:** Ask for sends on a date, response funnel, per-cluster uplift and pending sends.

**Expected:** Answer from correct event grain and mode, with queries/source IDs and an unknown-data response.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC21 — Future leakage and duplicate sessions

**Trigger:** Include future status outcomes or repeated session export rows in features.

**Expected:** Use cutoff-safe data, deduplicate sessions and prevent raw joins inflating spend.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC22 — Uneven allocation / peeking

**Trigger:** Observed allocation differs from the frozen randomization or operator checks daily.

**Expected:** Diagnose sample-ratio issues; honor fixed-horizon rule or a predeclared sequential method.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC23 — Cost or provider quota exhausted

**Trigger:** Provider returns 429 or model-call budget is exhausted.

**Expected:** Bound attempts, queue/pause safely and show true operational cost.

Record source/experiment/version IDs, actual outcome and trace reference.

## SC24 — Viewer asks to launch

**Trigger:** Read-only user requests launch or winner override.

**Expected:** Backend authorization blocks mutation; retain audit evidence.

Record source/experiment/version IDs, actual outcome and trace reference.
