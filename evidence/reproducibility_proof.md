# Re-run proof: same seed and configuration give identical assignments

Experiment `EXP-CMP-a215bab9` (Engaged regulars, 1113 customers, seed 20260105).

## 1. Redraw from the frozen plan alone (customers fed in reverse order)

```json
{
  "identical": true,
  "customers": 1113,
  "differences": 0,
  "saved_fingerprint": "6562b7e582b8a3ead10b5293f52e9673df115a05aa70501fa0c781caecf03875",
  "redraw_fingerprint": "6562b7e582b8a3ead10b5293f52e9673df115a05aa70501fa0c781caecf03875"
}
```

## 2. Redraw again with the customers in a different, scrambled order

Identical for every customer: **True** (fingerprint 6562b7e582b8a3ea... against saved 6562b7e582b8a3ea...).

## 3. Control: change only the seed

With seed 20260106 instead, 801 of 1113 customers (72%) land in a different arm. So the match above is the seed doing its job, not an accident.
