# Real-world tools and cost efficiency

Demonstrate two working external capabilities beyond the model call:
1. Durable hosted data/auth for campaigns, assignments or audit records, with scoped
   access and persistence after restart.
2. Real external messaging to verified, opted-in classmates, with provider and
   recipient-side evidence. Email or browser push is sufficient.
A provider can supply both capabilities. Another pair requires a documented mapping
to equivalent operational value. More tools do not automatically earn higher marks.

## Candidates to investigate
- Supabase data/auth: https://supabase.com/pricing
- Firebase Cloud Messaging: https://firebase.google.com/products/cloud-messaging
- Resend email: https://resend.com/pricing
Checked 5 December 2026; verify official pricing and prerequisites at submission.
Consider free-tier quotas, project pause, sender/domain verification, browser HTTPS/
service-worker setup, recipient registration, token handling and account-wide limits.
No provider, paid subscription or specific framework is mandatory. Do not assume
ChatGPT subscription access includes model API calls. A genuinely used local model
is acceptable if hardware/latency are disclosed. Faker/NumPy/SciPy are optional for
simulation; a mock or print('sent') does not prove a real messaging integration.

## Measurement and two projections
Record at least one complete simulated experiment and 20 marketing questions,
plus actual LIVE_TEST sends. Separate model tokens/calls, data requests, storage,
provider sends, retries, latency, cash cost, gross usage cost and free allowance/credit.
Report setup/domain cost separately. Disclose local compute/hardware exclusions.

Project the same 30-day benchmark for every team:
- 10 campaigns, each evaluating 5,000 synthetic customers (50,000 simulated outcomes).
- 500 marketing assistant questions.
- 100 actual peer test messages, with stated recipient fan-out.
Then provide a SEPARATE hypothetical production estimate for 50,000 actual provider
messages/month at the chosen channel's eligible pricing. Do not send that workload.
A free classroom demo does not establish a free commercial workload.

Use measured average tokens/calls/latency and document sample variability. Account
for errors, retry volume, storage and egress; do not reset a monthly free allowance
for every campaign. Record actual currencies and dated FX assumptions if converting.
Compare at least one alternative at equivalent features, response quality, safety
and stated latency. Report the trade-off instead of merely naming a cheap service.
Suggested development ceiling is INR 500/team, configurable downwards; no spend is
required or authorized by this suggested limit. Use app-level call/attempt budgets.

Complete `templates/tool_cost_ledger.csv` and `templates/model_usage.csv`; include
redacted provider receipts. No real endpoint addresses or credentials in submissions.
