# Authorization deny log

Forbidden actions were tried through the real API. The server refuses each one and writes a row to `audit.trace_log`; the trace ID is also in the error message. The rows below are copied from that table.

## What was tried

| attempt | request | answer | trace_id |
|---|---|---|---|
| Viewer creates a campaign | POST /campaigns | 403 | trc_0e0bd803422b4dcf89f2acdc63f0a64b |
| Viewer approves a campaign | POST /campaigns/CMP-DEMO/approve | 403 | trc_71b58683bc0a4c9785cd319ab786ef54 |
| Analyst approves a campaign | POST /campaigns/CMP-DEMO/approve | 403 | trc_f0b650f48ac346fbb6c8e6e884b12dfa |
| Manager approves a campaign | POST /campaigns/CMP-DEMO/approve | 403 | trc_42f0ec844e9e460889627c4105a121c7 |
| No login at all | POST /campaigns | 401 | trc_cbd0523a3b6842b28a841acd8d96bbc8 |

## What `audit.trace_log` recorded

| occurred_at | actor_id | actor_role | action | outcome | reason_code | trace_id |
|---|---|---|---|---|---|---|
| 2026-12-18 23:09:09.254417+00:00 | viewer | viewer | POST /campaigns | BLOCKED | ROLE_NOT_ALLOWED | trc_0e0bd803422b4dcf89f2acdc63f0a64b |
| 2026-12-18 23:09:09.276440+00:00 | viewer | viewer | POST /campaigns/CMP-DEMO/approve | BLOCKED | ROLE_NOT_ALLOWED | trc_71b58683bc0a4c9785cd319ab786ef54 |
| 2026-12-18 23:09:09.281339+00:00 | analyst | analyst | POST /campaigns/CMP-DEMO/approve | BLOCKED | ROLE_NOT_ALLOWED | trc_f0b650f48ac346fbb6c8e6e884b12dfa |
| 2026-12-18 23:09:09.286764+00:00 | manager | manager | POST /campaigns/CMP-DEMO/approve | BLOCKED | ROLE_NOT_ALLOWED | trc_42f0ec844e9e460889627c4105a121c7 |
| 2026-12-18 23:09:09.291053+00:00 | None | None | POST /campaigns | BLOCKED | NOT_LOGGED_IN | trc_cbd0523a3b6842b28a841acd8d96bbc8 |
