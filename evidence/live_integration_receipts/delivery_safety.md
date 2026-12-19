# Delivery safety scenarios

Run with a pretend provider (nothing left the computer), on the real campaign, consent and dispatch code, then rolled back. The two-worker check is in [concurrency_check.md](concurrency_check.md).

## SC16: a synthetic identity cannot reach the live route

- Registering the seed customer's `.test` address: **SYNTHETIC_ADDRESS**
- Registering a `TEST_PUSH_` token: **SYNTHETIC_ADDRESS**
- Queueing a send to the synthetic customer CU000001: **UNKNOWN_RECIPIENT**

## SC17: two personas, one mailbox

- The same mailbox written another way (capitals, dots, `+tag`, googlemail) gave the same person: **True**, new person created: **False**
- Two campaigns queued (SND-a0662199d0bf, SND-f520b6595db5); a third this week: **FREQUENCY_CAP_REACHED**

## SC06: timeout, repeated request and duplicate callback

- Asking for the same send again returned the same one: **True** (SND-a0662199d0bf)
- The send whose provider call timed out: **ATTEMPTED OUTCOME_UNKNOWN_DO_NOT_RESEND after 1 attempt(s)**; a later run did not send it again (messages accepted by the pretend provider: 1, both runs together)
- The same click callback delivered twice: **1 event** stored
- Gmail offers no webhooks, so the callback that can repeat is the recipient's link press.

## SC15 and SC05: no response, rejection and opt-out are different states

- Accepted, recipient did nothing: **ACCEPTED  after 1 attempt(s)**, 0 events (no delivery or open is assumed)
- Refused by the provider: **FAILED REJECTED after 1 attempt(s)**
- Queued, then the person opted out: **BLOCKED OPTED_OUT after 0 attempt(s)**
- A bounce that arrives after acceptance is only visible in the sending mailbox; this project does not read it and never sets DELIVERED or BOUNCED.

## SC19: restart in the middle of a send

- A worker stopped after marking the send and before recording the answer: **ATTEMPTED  after 1 attempt(s)**
- Messages the restarted worker sent: **0** (a person must check the mailbox before anything is resent)

## SC23: provider limit and budget

- Provider keeps answering "try later": **FAILED RETRIES_EXHAUSTED after 3 attempt(s)**, with waits of 1 and 2 minutes
- Budget used up: **QUEUED BUDGET_EXHAUSTED after 0 attempt(s)**
- Gmail costs nothing per message, so the cost below is the pretend provider's nominal INR 0.08. The model-call budget is Phase 8.

| attempt_number | outcome | error | cost_inr | attempted_at |
|---|---|---|---|---|
| 1 | RETRY | smtp 421 | 0.0800 | 2026-12-19 12:00:00+05:30 |
| 2 | RETRY | smtp 421 | 0.0800 | 2026-12-19 12:10:00+05:30 |
| 3 | RETRY | smtp 421 | 0.0800 | 2026-12-19 12:20:00+05:30 |
