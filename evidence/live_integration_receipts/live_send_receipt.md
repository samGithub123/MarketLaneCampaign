# Live email receipt (redacted)

Read from the database. Recipients appear only as internal IDs: no names, addresses, links or passwords. `ACCEPTED` means Gmail took the message; delivery and opening are **not** reported by Gmail and are never claimed.

## Recipients

| recipient_id | consent_status | created_at |
|---|---|---|
| RCP-10cf2d76 | OPTED_IN | 2026-12-19 16:44:51.343330+05:30 |
| RCP-96aa01d9 | PENDING | 2026-12-19 16:49:50.891553+05:30 |

## Consent history

| recipient_id | status | how | trace_id | changed_at |
|---|---|---|---|---|
| RCP-10cf2d76 | PENDING | registered | trc_56a18377cc8948f192f32121b6b1c5ce | 2026-12-19 16:44:51.343330+05:30 |
| RCP-96aa01d9 | PENDING | registered | trc_22f90619ac7a4583a6f3bd437fecf3de | 2026-12-19 16:49:50.891553+05:30 |
| RCP-10cf2d76 | OPTED_IN | confirmation link | trc_e0ef389d271e4688b867d416520c063e | 2026-12-19 18:06:03.267369+05:30 |

## Logical sends made through Gmail

| send_id | campaign_id | recipient_id | snapshot_id | variant_label | routing | mode | state | attempts | queued_at | accepted_at | trace_id |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SND-a2d09f23df81 | CMP-6e8277c7 | RCP-10cf2d76 | SNP-CMP-6e8277c7-A-v1 | A | FIXTURE | LIVE_TEST | ACCEPTED | 1 | 2026-12-19 18:06:45.846675+05:30 | 2026-12-19 18:06:45.914484+05:30 | trc_da9ff849f43b437f8447a0c2e6407a9d |

## Provider attempts (request and response)

`provider_message_id` is the Message-ID this project put on the email; it can be searched for in the sending mailbox.

| send_id | attempt_number | provider | outcome | provider_message_id | latency_ms | cost_inr | attempted_at |
|---|---|---|---|---|---|---|---|
| SND-a2d09f23df81 | 1 | gmail | ACCEPTED | <179768380593.2660.7734043521557359783@marketlane.local> | 4625 | 0.0000 | 2026-12-19 18:06:45.914484+05:30 |

## What the recipient did

| event_id | send_id | event_type | mode | occurred_at |
|---|---|---|---|---|
| EVT-c3b3cf8ad600f520 | SND-a2d09f23df81 | CLICKED | LIVE_TEST | 2026-12-19 18:12:58.806849+05:30 |
| EVT-ad966639bc57e07b | SND-a2d09f23df81 | MOCK_CHECKOUT | LIVE_TEST | 2026-12-19 18:13:01.760861+05:30 |

## Audit trail

| occurred_at | action | outcome | reason_code | entity_id | trace_id |
|---|---|---|---|---|---|
| 2026-12-19 18:02:14.000409+05:30 | SEND_CONFIRMATION | ALLOWED | None | RCP-10cf2d76 | trc_94cf53b3ff494816ac6caf0487eeaf82 |
| 2026-12-19 18:05:50.074417+05:30 | SEND_CONFIRMATION | ALLOWED | None | RCP-10cf2d76 | trc_1a3216b3eda4413cb3fd7b748b60bf77 |
| 2026-12-19 18:06:03.267369+05:30 | LINK_CONFIRM | ALLOWED | None | RCP-10cf2d76 | trc_e0ef389d271e4688b867d416520c063e |
| 2026-12-19 18:06:50.546116+05:30 | DISPATCH | ALLOWED | None | SND-a2d09f23df81 | trc_7ede81f42398409e8c16c5973fe3f648 |
| 2026-12-19 18:12:58.806849+05:30 | LINK_CLICK | ALLOWED | None | RCP-10cf2d76 | trc_382f0760cb41427b99577110d912adaa |
| 2026-12-19 18:13:01.760861+05:30 | LINK_CHECKOUT | ALLOWED | None | RCP-10cf2d76 | trc_4c1d72d02c6142fda0822c18ebe148b0 |

## Limits of this evidence

- The links pointed at this computer (localhost) unless a tunnel address was set, so it does not show a message opened on another person's device.
- Recipient-side screenshots are taken by hand; blur addresses and links before adding them here.
