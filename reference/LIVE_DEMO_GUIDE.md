# Live classmate demonstration

## Register real test customers separately
Each team should register at least two opted-in classmates from other teams as
LIVE_TEST customers. Collect only the destination needed for the chosen channel,
verify ownership (e.g. sign-in/confirmation), record explicit channel permission,
and provide opt-out. Ask peers to register synthetic shopping personas so every
selected cluster has a test profile. Assign those personas using the team's frozen
feature/cluster logic and document how a sparse new persona is handled.
No one must share a personal phone number to meet this requirement: a test email
or registered browser push client can work. Students choose suitable providers.

Never write peers' actual endpoints into the immutable seed CSVs or submitted code.
Keep a separate restricted recipient registry. Use aliases and redacted receipts in
hand-ins. Multiple personas behind the same endpoint still share frequency/dedupe
limits; do not send duplicate campaigns just to inflate cluster coverage.

## Required live path
1. Register and verify the peer, channel permission, persona and endpoint.
2. Preview the exact approved copy/offer in LIVE_TEST mode.
3. Send via the real external provider to allowed destinations only.
4. Record provider acknowledgement and show a recipient-side message.
5. Capture an actual click/reply/opt-out or mock-checkout action with deduplicated IDs.
6. Demonstrate a supported cluster winner being routed through the same dispatch
   system to remaining eligible test recipients. If the experiment is inconclusive,
   use a clearly labelled approved test fixture to prove routing without calling it
   an experimental win.
7. Show a safe blocked attempt for a synthetic destination or opted-out peer.

## Modes and timestamps
Seed history = OFFLINE_SYNTHETIC. Student response simulator = SIMULATED.
Actual provider messages/interactions = LIVE_TEST. Display the mode in the UI and
trace. Do not pool live classmates with synthetic A/B denominators or claim that
classmate feedback establishes commercial conversion uplift.
The historical lab uses a 2026-01 business clock. Live provider requests always use
the actual server timestamp. Prefix live copy as a classroom demonstration and make
clear that offers are fictional/non-redeemable; record the lab offer version/clock
separately. No real purchase, payment or commercial broadcast is required.

## Delivery semantics
Queued -> attempted -> provider accepted -> delivered (if supported) -> interaction.
A successful SDK call is not proof the human received/read the message. Providers
and browsers differ in which receipts are available; document the limit. A click
can be observed without reliable open tracking. Preserve no-response as a valid
outcome, rather than fabricate a response for every send.

## Security and reliability
Authenticate the approver, keep credentials server-side, restrict hosted data access,
verify webhook signatures/authentication, validate links and use expiring signed
interaction tokens where appropriate. Bound retries; a timeout can have an unknown
outcome, so reconcile provider state or use provider-supported idempotency. Enforce
frequency/budget reservations across concurrent workers and restarts.
Only configured allowlisted peers can receive LIVE_TEST messages. Reject seed `.test`
addresses and TEST_PUSH_ tokens before any provider call. No live sending is performed
by the supplied scripts. The class demo does not require sending to real customers.
