# Simulator contract summary
Students implement their own response model. Inputs include run ID, fixed seed,
customer profile/history, arm, versioned message, offer, channel, send time and prior
contact load. Outputs are timestamped, deduplicated events and outcome amounts.
Build p(outcome | customer, treatment, context), not one fixed response probability
or an always-winning A/B label. Use seeded NumPy/SciPy/random sampling. Faker can
create identities; it does not model response causality for you.
Include baseline organic purchase for every arm including control; message delivery,
interaction, treatment response, contact fatigue, opt-out and returns. The same
message can perform differently across customer profiles. Identical copies/attributes
have equal expected response independent of arm ID. Use stable seeds derived from
run/customer/event identity so input row order does not change a customer's outcome.
Replays of a send/event ID must not create new attempts or favorable re-rolls.
Do not use an LLM's opinion of copy quality as the sole outcome generator. Record
any style/relevance mapping and keep it fixed before evaluation. A structured tag
cannot override inconsistent message text or approved offer terms.
Label all generated outcomes SIMULATED. Live peer clicks/replies are separate
LIVE_TEST evidence and cannot validate synthetic business uplift or sales revenue.
