# Simulator

`marketlane_sim` invents what assigned customers do, so the experiment process can be exercised. Pure Python, no database.

| File | What it holds |
|---|---|
| `marketlane_sim/policy_v1.json` | The rules: rates measured from history, and assumed message effects |
| `marketlane_sim/policy.py` | Loads, checks and fingerprints the policy; sensitivity variants |
| `marketlane_sim/model.py` | What one customer does: bounce, open, click, buy, refund, unsubscribe, contribution |

The database side (profiles, safety checks at send time, saving runs) is in `backend/app/modules/simulation/`.
Tests are in `backend/tests/test_simulator*.py` and `test_simulation_*.py`.

Simplifications, besides those listed in the policy: at most one order per customer in the window, and an offer's
discount applies to any buyer who opened the message and whose basket meets the minimum (the order's category is not simulated).
