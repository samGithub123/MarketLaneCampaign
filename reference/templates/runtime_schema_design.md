# Runtime data design prompts
Design your own schema and invariants. Consider experiments, versions, segments,
assignments, outcomes, consent events, approvals, jobs, attempts and callbacks.
- CONTROL assignments can have purchases with no delivery record.
- Unique logical recipient/experiment/message-version send, with provider attempts
  represented separately and reconciliation for unknown timeout outcomes.
- Idempotent callback events, immutable assignment/copy versions and stable seeds.
- One customer/arm per experiment; protected holdout and untouched rollout pool.
- Budget and rolling contact-frequency reservations safe under concurrent workers.
- Separate synthetic identities from verified live endpoints; cap physical recipients.
- Persist business_time and actual_observed_at separately when clocks differ.
These are design prompts, not a completed runtime schema or application.
