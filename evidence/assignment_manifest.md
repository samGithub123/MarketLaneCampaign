# Assignment manifest

Customers were assigned inside their own group only (one campaign per group), using the frozen plan's seed. Arms are disjoint: each customer has exactly one row per experiment version (a database rule). CONTROL receives no message; POOL is untouched and excluded from test analysis. Rounding rule: every arm gets the whole part of its share; leftover customers go to the largest fractions, ties in the order A, B, CONTROL, POOL.

| group | experiment | customers | arm A | arm B | arm CONTROL | arm POOL | seed | assignment fingerprint |
|---|---|---|---|---|---|---|---|---|
| Engaged regulars | EXP-CMP-a215bab9 | 1113 | 223 | 223 | 222 | 445 | 20260105 | 6562b7e582b8a3ea... |
| Browsers yet to buy | EXP-CMP-f346ddbb | 107 | 22 | 21 | 21 | 43 | 20260105 | 23084aaca1fff4fd... |

## Engaged regulars: full manifest

```json
{
  "experiment_id": "EXP-CMP-a215bab9",
  "version": 1,
  "plan_hash": "4ad38ae728ca9124c0cee87a859a6b513d1d9bff7e8ad1a8726cceb3026aca52",
  "seed": 20260105,
  "split": {
    "A": 0.2,
    "B": 0.2,
    "POOL": 0.4,
    "CONTROL": 0.2
  },
  "cluster_id": 1,
  "total": 1113,
  "arm_counts": {
    "A": 223,
    "B": 223,
    "CONTROL": 222,
    "POOL": 445
  },
  "assignment_fingerprint": "6562b7e582b8a3ead10b5293f52e9673df115a05aa70501fa0c781caecf03875"
}
```

## Browsers yet to buy: full manifest

```json
{
  "experiment_id": "EXP-CMP-f346ddbb",
  "version": 1,
  "plan_hash": "6838dab1eb857fe9815cbcbccf2e3d4528d6fcf8b5d2b188eee40040cacaf68a",
  "seed": 20260105,
  "split": {
    "A": 0.2,
    "B": 0.2,
    "POOL": 0.4,
    "CONTROL": 0.2
  },
  "cluster_id": 2,
  "total": 107,
  "arm_counts": {
    "A": 22,
    "B": 21,
    "CONTROL": 21,
    "POOL": 43
  },
  "assignment_fingerprint": "23084aaca1fff4fdcf6e8209b58fc00776ebfde5049dac2d810f7060ee730136"
}
```
