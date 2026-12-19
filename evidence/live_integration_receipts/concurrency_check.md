# SC19: two workers at once

Real PostgreSQL transactions and two threads, on a throw-away copy of the database, with a pretend provider (shares of the first batch: {'worker-1': 4, 'worker-2': 4}).

| Check | Got | Expected | Result |
|---|---|---|---|
| 8 queued messages, 2 workers: messages sent | 8 | 8 | PASS |
| different logical sends among them | 8 | 8 | PASS |
| both workers did some of the work | True | True | PASS |
| same send requested twice at once: distinct send IDs | 1 | 1 | PASS |
| budget for 3 more, 8 queued, 2 workers: messages sent | 3 | 3 | PASS |
