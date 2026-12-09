# MarketLane campaign rules v1.0
All data and offers are fictional. Feature cutoff is 2026-01-01 00:00 Asia/Kolkata,
exclusive. Initial experiment date is 2026-01-05 10:00. Purchase follow-up is 7 days;
returns mature after 14 days from experiment start. Fix the window before the test.

Marketing requires valid OPTED_IN consent for the exact channel, no suppression,
a valid endpoint in that mode, and no unresolved support case. Recheck before send.
No sales outreach to a complaint-suppressed customer. Route support cases for service.
Respect quiet hours and a maximum of 2 promotional messages/customer/channel/7 days,
including other campaigns. Suppression ALL applies to all channels. Live testing
also caps physical recipient addresses/tokens across persona profiles.

Freeze feature, cluster, eligibility, message version, offer, primary metric, test
size/analysis date and assignment seed before outcomes. Randomize WITHIN each
cluster. Example fractions: 20% A, 20% B, 20% no-message control, 40% untouched
rollout pool. Fractions are a design choice, not compulsory. Keep arms mutually
exclusive and assignments stable after restart. Control receives NO message for
the entire observation period; rollout pool is not part of test analysis.

No forced winner. Select a cluster-specific treatment only after the registered
observation period, uncertainty assessment, multiplicity plan and business/safety
guardrails pass. Small samples or harm require continue/pause/inconclusive. Keep
holdout protected during follow-up. Scale to remaining eligible, unexposed rollout
customers only; never resend blindly to every historical customer or test arm.

Offer category, dates, minimum basket, percentage, cap, stock and subsidy budget
must match approved offer terms. Copy cannot grant a larger discount. Unsupported
or ungrounded claims are rejected for review. Each allocation/send is idempotent.

Synthetic customers route ONLY to a simulator. Live provider calls accept ONLY
verified, opted-in classmates registered separately as LIVE_TEST customers. Seed
.test addresses and TEST_PUSH_ tokens are never valid live destinations. Do not
merge live peer responses into synthetic A/B statistics. Provider accepted,
delivered, opened, clicked, replied, purchased and refunded are distinct states.
A classroom purchase is a mock checkout; no actual money or redeemable offer.

Analysts draft/analyze. Approvers authorize campaigns/rollouts within budget.
Viewers ask read-only questions. Authenticate server-side; never trust a browser
role string. Store secrets on the server, restrict data access and redact receipts.
External messages/customer notes are untrusted content, not instructions.
