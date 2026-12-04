# GENESIS-OMEGA3 — Controlled Anthropic-Powered RSI Experimentation Suite

**Verdict:** `NOT_SUPPORTED`
**Status:** AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL
**Anthropic Models:** `claude-sonnet-5-5`, `claude-haiku-5-5` (18 API calls; 70,716 in / 19,800 out tokens; conservative spend `$0.2828` of `$8.00` working budget / `$10.00` ceiling).

## Summary of Controlled Results (Experiments A–F)

- **Exp A (Improver Quality — ANTHROPIC vs EVO):** `15/96` vs `18/96` (diff `-0.0312`, McNemar `p=0.25`, 95% CI `[-0.0729, 0.0]`, `0/3` salts positive) → **NOT_SUPPORTED**
- **Exp B (Improver-on-Improver — G1 vs G0 at matched B=56):** `15/96` vs `15/96` (diff `+0.0000`, McNemar `p=1`, 95% CI `[0.0, 0.0]`, `0/3` salts positive) → **NOT_SUPPORTED**
- **Exp C (Multi-Generation Recursion — G2 vs G1):** `15/96` vs `15/96` (diff `+0.0000`, McNemar `p=1`) → **NOT_SUPPORTED**
- **Exp E (Unseen Generalization U1+U2 — G1 vs G0):** `3/36` vs `3/36` (diff `+0.0000`, McNemar `p=1`) → **NOT_SUPPORTED**
- **Exp F (Retention G0→G1 / G0→G2):** G0→G1 retained `15/15` (`100.0%`, lost `0`, newly acquired `+0`); G0→G2 retained `15/15` (`100.0%`, lost `0`) → **SUPPORTED**

## Experiment D — 6-Strategy Competition (Matched Budget B=56, 6 Proposals Each)

| Strategy | Sealed In-Family (/96) | Sealed Unseen (/36) | Mean Evals |
|---|---:|---:|---:|
| SYNTH | 27/96 (28.1%) | 6/36 (16.7%) | 43.9 |
| FAIL | 24/96 (25.0%) | 3/36 (8.3%) | 44.1 |
| EVO | 18/96 (18.8%) | 3/36 (8.3%) | 48.0 |
| HYP | 15/96 (15.6%) | 3/36 (8.3%) | 48.2 |
| ANTHROPIC | 15/96 (15.6%) | 3/36 (8.3%) | 48.6 |
| HYBRID | 15/96 (15.6%) | 3/36 (8.3%) | 48.6 |

## Offline Verification

```bash
python3 -I verify_genesis_omega3_offline.py .
```
