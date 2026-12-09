# Response simulator — students implement this

## Why it exists
There are thousands of synthetic customers but only a classroom of live peers.
The simulator exercises the business experiment at scale; live messages prove the
integration. They answer different questions and must remain separate in reporting.

## Required contract
Input: run/experiment ID, fixed seed, assignment ID, customer ID, feature/profile
snapshot, message/version or no-message control, approved offer, channel, language,
send time, contact history, costs and observation clock.
Output: stable event IDs, assignment/customer IDs, simulated business timestamps,
mode, event type, outcome amounts and a trace of the versioned simulation policy.
Control has no logical send/provider ID; it still has an outcome window and organic
purchase process. Seed supplier-style histories are not an implementation of this.

Use `starter/contracts.py` as an optional interface. The Python-standard-library
sampling primitive demonstrates seed stability only. You can instead use NumPy
Generator/binomial, SciPy distributions or other suitable libraries. Faker helps
create synthetic identities, not response probabilities or causal assumptions.

## Model behaviour
1. Build plausible baseline purchase probability from pre-cutoff customer evidence.
2. Apply customer-message/context interactions: category relevance, declared language,
   channel, value/loyalty/discovery framing, approved offer, timing and contact fatigue.
3. Simulate delivery failure separately from engagement. Model opens, clicks/replies,
   organic and treatment-related purchases, unsubscribe and later refunds.
4. Compute discounts and contribution from actual simulated purchase amounts using
   approved terms. Include customers with no outcome and negative-value outcomes.
5. Return events over time. A campaign is not mature immediately after dispatch.

Document the probability model, parameters, calibration rationale and limitations.
No fixed best message, magic cluster-ID rule or always-winning arm label. Numeric
cluster IDs can permute without changing customer behaviour. Copy/offer attributes
must be derived consistently from immutable content, not edited after outcomes.
If an LLM assigns style/relevance tags, validate them and freeze them before testing;
its aesthetic judgement cannot be the only response generator.

## Invariants and acceptance checks
- Same run, seed, customer, message and context -> same logical events on replay.
- Row order/batch size does not change a customer's draws; no favorable rerolls.
- Every probability is in [0,1]; amounts/IDs/times have validated types and units.
- Identical treatment content/attributes -> equal expected response, irrespective
  of A/B labels; independent random samples can still differ by chance.
- Every control customer can purchase organically, but never receives a message.
- Purchase may occur without an observed click. Refund requires a prior purchase;
  refunds cannot exceed after-discount receipts. Later events are not visible early.
- Repeating a webhook/event does not create extra clicks, buyers or revenue.
- Consent/frequency/stock/budget checks occur before dispatch, independent of how
  favorable the simulation probabilities appear.
- Repeated safe contacts and a saturated audience can have different response;
  your fatigue model must vary outcomes without inventing send permission.
- Different clusters can prefer different treatment bundles. Never encode the team’s
  discovered cluster number as an unconditional winner or expose hidden answer labels.

## Useful libraries / references
https://numpy.org/doc/stable/reference/random/generated/numpy.random.Generator.binomial.html
https://docs.scipy.org/doc/scipy/reference/stats.html
https://faker.readthedocs.io/en/master/
Check API versions and pin dependencies you actually use. No paid synthetic-data
library is required. Probabilistic output is still an assumption, not real customer
response; report sensitivity to at least one plausible parameter/seed change.

## What to demonstrate
One cluster with differing plausible responses, an identical-copy/null test, an
organic control purchase, a bounce/no-response case, a delayed refund, replay
stability and a changed-seed sensitivity check. Where data is inconclusive, show
that status rather than editing the model until the campaign wins.
