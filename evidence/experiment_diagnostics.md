# Experiment diagnostics: SRM, small groups, peeking and identical messages

All results come from the real API and engine on the real groups, inside a rolled-back transaction.

## SC22 uneven allocation: sample-ratio mismatch (SRM)

A chi-square test compares observed arm counts with the planned split. A p-value below 0.001 is flagged (the split would happen by chance less than 1 time in 1,000), and the decision gate then refuses to call a winner.

### The real assignment (Engaged regulars)

```json
{
  "status": "OK",
  "p_value": 0.999953,
  "statistic": 0.003,
  "cutoff": 0.001,
  "observed": {
    "A": 223,
    "B": 223,
    "CONTROL": 222,
    "POOL": 445
  },
  "expected": {
    "A": 222.6,
    "B": 222.6,
    "CONTROL": 222.6,
    "POOL": 445.2
  }
}
```

### A made-up lopsided split (300 / 150 / 222 / 441), to show the alarm

```json
{
  "status": "FLAGGED",
  "p_value": 0.0,
  "statistic": 50.632,
  "cutoff": 0.001,
  "observed": {
    "A": 300,
    "B": 150,
    "CONTROL": 222,
    "POOL": 441
  },
  "expected": {
    "A": 222.6,
    "B": 222.6,
    "CONTROL": 222.6,
    "POOL": 445.2
  }
}
```

### A made-up split with ordinary random noise (235 / 212 / 230 / 436): not flagged

```json
{
  "status": "OK",
  "p_value": 0.65224,
  "statistic": 1.632,
  "cutoff": 0.001,
  "observed": {
    "A": 235,
    "B": 212,
    "CONTROL": 230,
    "POOL": 436
  },
  "expected": {
    "A": 222.6,
    "B": 222.6,
    "CONTROL": 222.6,
    "POOL": 445.2
  }
}
```

### The gate on the lopsided counts, at the planned analysis time

```json
{
  "winner_allowed": false,
  "blockers": [
    "SAMPLE_RATIO_MISMATCH"
  ]
}
```

## SC22 peeking: one fixed look at maturity

The plan fixes the analysis at 2026-01-19 10:00:00 (start 2026-01-05 10:00:00 plus 14 days). Any earlier look is logged as INTERIM and cannot call a winner.

### A look on day 3

```json
{
  "at": "2026-01-08 10:00:00",
  "analysis_at": "2026-01-19 10:00:00",
  "winner_allowed": false,
  "note": "Interim look: results are labelled interim and cannot call a winner.",
  "trace_id": "trc_60907847b043409a804a5f206e19f23a"
}
```

### The gate on day 3

```json
{
  "winner_allowed": false,
  "blockers": [
    "NOT_MATURE"
  ]
}
```

### The look at maturity

```json
{
  "at": "2026-01-19 10:00:00",
  "analysis_at": "2026-01-19 10:00:00",
  "winner_allowed": true,
  "note": "Final look at maturity.",
  "trace_id": "trc_da5ad09ac6ea44cbb53efc96ef6b8237"
}
```

### The gate at maturity

```json
{
  "winner_allowed": true,
  "blockers": []
}
```

### The permanent log of all checks and looks

| diagnostic_id | kind | status | checked_by | created_at | trace_id |
|---|---|---|---|---|---|
| 93 | PEEK | FINAL | analyst | 2026-12-19T06:51:54.254585+05:30 | trc_da5ad09ac6ea44cbb53efc96ef6b8237 |
| 92 | PEEK | INTERIM | analyst | 2026-12-19T06:51:54.254585+05:30 | trc_60907847b043409a804a5f206e19f23a |
| 91 | IDENTICAL_VARIANTS | OK | analyst | 2026-12-19T06:51:54.254585+05:30 | trc_96eef87428c64805b8c74a5ae9d99c7e |
| 90 | POWER | OK | analyst | 2026-12-19T06:51:54.254585+05:30 | trc_96eef87428c64805b8c74a5ae9d99c7e |
| 89 | SRM | OK | analyst | 2026-12-19T06:51:54.254585+05:30 | trc_96eef87428c64805b8c74a5ae9d99c7e |

## SC08 tiny group: no forced winner

Browsers yet to buy has only a handful of eligible customers by email, so each arm is far below the planned minimum of 100. The engine records INSUFFICIENT_EVIDENCE and blocks any winner, even at maturity.

### Power check for that group

```json
{
  "status": "FLAGGED",
  "smallest_arm": 21,
  "min_n_per_arm": 100,
  "detectable_points": 30.9,
  "result": "INSUFFICIENT_EVIDENCE"
}
```

### The gate for that group at the planned analysis time

```json
{
  "winner_allowed": false,
  "blockers": [
    "INSUFFICIENT_EVIDENCE"
  ]
}
```

## SC09 identical A and B: no copy is called the winner

Messages A and B were made word-for-word identical inside this rolled-back transaction (frozen snapshots are normally permanent). The engine detects it and the gate refuses a winner, so a chance difference between the two cannot crown a copy. (The simulated outcomes for this case are Phase 5; the analysis side is Phase 6.)

### The identical-message check

```json
{
  "status": "FLAGGED",
  "identical": true
}
```

### The gate at maturity

```json
{
  "winner_allowed": false,
  "blockers": [
    "IDENTICAL_VARIANTS"
  ]
}
```
