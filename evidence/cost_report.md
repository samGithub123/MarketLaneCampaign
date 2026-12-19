# Cost report

Measured from this project's database. Prices read on 2026-12-19; USD 1 = INR 92.31 (rate of 2026-12-18).

## Actual spend so far

| Item | Measured |
|---|---|
| Model calls (all, including setup checks) | 70, of which 4 failed |
| Tokens in / out | 28090 / 1908 |
| Model cost | USD 0.005358 (INR 0.49) |
| Real emails | 3, 0 campaign attempt(s) not accepted; cost 0 |
| Database size | 121 MB |
| Setup cost | 0 (no domain, no subscription) |
| Against the INR 500 ceiling | INR 0.49 used |

The model cost assumes paid credit with no free allowance. A few calls made on throw-away database copies while developing are not in this ledger (the model comparison reports its own cost).

## Classroom month (the course benchmark)

- 10 campaigns x 5000 customers: no external cost. About 309 MB of event storage for 87713 events (measured bytes per stored event: 3693). Time: evidence/load_benchmark.md.
- 500 marketing questions: 1.73 calls each on average, USD 0.0723 (INR 6.67), from 37 measured questions.
- 100 peer test emails: USD 0, within Gmail's 500 a day.

## Production estimate (not sent)

- 50000 emails a month is about 1666 a day, more than a personal Gmail account allows (500).
- With Amazon SES: USD 5.00 a month a la carte (INR 462), or USD 8.00 on the Essentials plan, before attachments, domain and support.
- A hosted database, a public web address and monitoring would be needed and are not estimated.

## Trade-offs

- Gmail against SES: free and no domain needed, but a low daily limit and no delivery or bounce reports to this system.
- OpenAI against a local model: see evidence/model_comparison.md (the local model was slower and routed fewer questions correctly, but costs nothing per call and sends no data out).
- gpt-4o-mini is marked deprecated by OpenAI, so a replacement would need the 20 questions run again.
- One gap: only one external service besides the model is used (email). No hosted database was set up.
