# CAIN-42 KSR-26 — Model-Invented Subgoal Miners (live Claude, recursive)

**Status:** `AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED`

Claude (claude-sonnet-5-5) wrote a latent-subgoal miner, saw only development-world measurements of it, and revised it for 3 generations. Every generation was then scored on 128 sealed worlds (2 committed salts x 64) inside PROOFLOOP bwrap. Final generation by the preregistered dev-only rule: **G3**.

## Pilot (development only)

| Gen | Dev hold-out (8 pilot worlds) |
|---|---:|
| no proposals | 0.2760 |
| G1 | 0.4141 |
| G2 | 0.4115 |
| G3 | 0.4375 |

## Sealed arms (128 worlds)

| Arm | Primary | Depth-2 | Depth-3 | Transfer | Charged | Bridges |
|---|---:|---:|---:|---:|---:|---:|
| `FROZEN` | 0.1848 | 0.2917 | 0.0779 | 0.1858 | 1120 | 0.0 |
| `FROZEN_2X` | 0.2504 | 0.3525 | 0.1482 | 0.2390 | 2240 | 0.0 |
| `SG` | 0.3994 | 0.4487 | 0.3501 | 0.3279 | 1120 | 20.7 |
| `CL_G1` | 0.3339 | 0.3723 | 0.2954 | 0.3054 | 1120 | 20.7 |
| `CL_G2` | 0.3214 | 0.3665 | 0.2764 | 0.2942 | 1120 | 20.7 |
| `CL_G3` | 0.3762 | 0.4055 | 0.3469 | 0.3479 | 1120 | 20.7 |
| `CL_FINAL` | 0.3762 | 0.4055 | 0.3469 | 0.3479 | 1120 | 20.7 |

## Hypotheses

| ID | Contrast | Endpoint | Δ | 95% CI | MDE80 | p (Holm) | Verdict |
|---|---|---|---:|---|---:|---:|---|
| H01 | CL_FINAL - FROZEN | sealed_depth3 | +0.2690 | [+0.2363, +0.3018] | 0.0464 | 0 | **CONFIRMED_DECISION_GRADE** |
| H02 | CL_FINAL - FROZEN_2X | sealed_depth3 | +0.1987 | [+0.1654, +0.2320] | 0.0471 | 0 | **CONFIRMED_DECISION_GRADE** |
| H03 | CL_G3 - CL_G1 | sealed_depth3 | +0.0515 | [+0.0251, +0.0779] | 0.0374 | 0.000181 | **CONFIRMED_UNDERPOWERED** |
| H04 | CL_FINAL - SG | sealed_depth3 | -0.0032 | [-0.0389, +0.0326] | 0.0506 | 0.57 | **UNDERPOWERED** |
| H05 | CL_FINAL - FROZEN | sealed_transfer | +0.1621 | [+0.1399, +0.1843] | 0.0314 | 0 | **CONFIRMED_DECISION_GRADE** |
| H06 | CL_FINAL - FROZEN | sealed_depth2 | +0.1138 | [+0.0968, +0.1307] | 0.0240 | 0 | **CONFIRMED_NONINFERIOR** |

## Gates

| Gate | Passed | Detail |
|---|---|---|
| G1_CHARGED_PARITY | PASS | 896 rows; 1x=1120, 2x=2240 |
| G2_NO_TRUNCATION | PASS | 3 calls, stop_reason=['end_turn'] |
| G3_API_CAP | PASS | $0.071374 of $1.00 |
| G4_AST_GUARD | PASS | {"1": [], "2": [], "3": []} |
| G5_PROOFLOOP_BWRAP | PASS | every model-arm row executed in bwrap --unshare-all, repo read-only, no network |
| G6_FALSEWORK | PASS | {"1": "REAL", "2": "REAL", "3": "REAL"} |
| G7_VERIFIER_AND_TAMPER | PASS | KSR-26 offline verifier: 86/86 checks pass (in bwrap); tamper 12/12 rejected |

API spend **$0.071374** (3 calls, claude-sonnet-5-5, 0 truncations required). External reproductions: **0**.

Limitations: constructed permutation substrate (KSR-24/25); one host; the model proposes code only and never evaluates, authorizes or seals; pilot feedback comes from 8 development worlds of one salt; selection among 3 generations is on dev only; no external reviewer; no third-party audit.

`AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED`. Entity: FIRME AI CORPORATION. Team: Vincent Noriega (founder) and his two co-founders.
