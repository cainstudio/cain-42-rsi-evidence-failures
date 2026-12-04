#!/usr/bin/env python3
"""Zero-dependency standalone offline verifier for GENESIS-OMEGA3. Imports NO CAIN code.

Usage:
    python3 -I verify_genesis_omega3_offline.py <bundle-dir>
"""
from __future__ import annotations
import hashlib, json, math, re, sys
from pathlib import Path

SECRET_RE = re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}")

def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def sha256_b(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def exact_mcnemar_p(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))

def main(bundle: Path) -> int:
    fails = []
    checks = 0
    def chk(name: str, cond: bool, detail: str = ""):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append({"check": name, "detail": detail})

    j = lambda fn: json.loads((bundle / fn).read_text(encoding="utf-8"))
    pre = j("GENESIS_OMEGA3_PREREGISTRATION.json")
    rep = j("GENESIS_OMEGA3_RUN_REPORT.json")
    rows_obj = j("GENESIS_OMEGA3_ROWS.json")
    salts = j("SALTS.revealed.json")
    ledger = j("GENESIS_OMEGA3_BUDGET_LEDGER.json")
    man = j("MANIFEST.json")
    mr = (bundle / "MERKLE_ROOT.txt").read_text(encoding="utf-8").strip()

    # 1. Salt commitment check
    chk("salt_commitment", sha256_b(canon(salts["salts"])) == pre["salt_commitment_sha256"] == rep["salt_commitment_sha256"])

    # 2. Manifest file hashes & Merkle root recomputation
    leaves = []
    for rel, exp in sorted(man["files"].items()):
        fp = bundle / rel
        chk(f"file_exists:{rel}", fp.exists())
        if fp.exists():
            got = sha256_b(fp.read_bytes())
            chk(f"sha256:{rel}", got == exp, f"{got}!={exp}")
            leaves.append(sha256_b(f"{rel}:{got}".encode("utf-8")))
    chk("merkle_root", sha256_b(canon(leaves)) == mr == man["merkle_root"])

    # 3. Secret redaction check across all bundle files
    for p in sorted(bundle.iterdir()):
        if p.is_file() and p.suffix in (".json", ".md", ".txt", ".py"):
            chk(f"no_secret:{p.name}", SECRET_RE.search(p.read_text(encoding="utf-8", errors="replace")) is None)

    # 4. Budget ledger hash chain & $10 ceiling check
    prev = "GENESIS"
    total_cons = 0.0
    for idx, e in enumerate(ledger.get("entries", [])):
        chk(f"ledger_prev:{idx}", e.get("prev_hash") == prev)
        body = {k: v for k, v in e.items() if k != "entry_hash"}
        eh = sha256_b(canon(body))
        chk(f"ledger_hash:{idx}", e.get("entry_hash") == eh)
        prev = eh
        total_cons += float(e.get("conservative_cost_usd", 0.0))
    chk("ledger_head", ledger.get("chain_head") == prev)
    chk("budget_under_working_cap", total_cons <= 8.00 + 1e-6, f"spent={total_cons}")
    chk("budget_under_hard_ceiling", total_cons <= 10.00 + 1e-6, f"spent={total_cons}")

    # 5. Recompute every arm's sealed counts & McNemar p-values from raw rows
    rows = rows_obj["rows"]
    by_arm_split: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        chk(f"budget_respected:{r['arm']}:{r['task_id']}", int(r["evals"]) <= int(r["budget"]))
        by_arm_split.setdefault((r["arm"], r["split"]), []).append(r)

    for arm in ("G0", "EVO", "HYP", "SYNTH", "FAIL", "ANTHROPIC", "HYBRID", "G1", "G2"):
        in_r = by_arm_split.get((arm, "sealed_in"), [])
        un_r = by_arm_split.get((arm, "sealed_unseen"), [])
        chk(f"in_count:{arm}", len(in_r) == 96 and sum(int(x["test_solved"]) for x in in_r) == rep["sealed_in_family"][arm]["pooled_solved"])
        chk(f"unseen_count:{arm}", len(un_r) == 36 and sum(int(x["test_solved"]) for x in un_r) == rep["sealed_unseen"][arm]["pooled_solved"])

    def recompute_mc(a: str, b: str, split: str):
        ra = [bool(x["test_solved"]) for x in by_arm_split[(a, split)]]
        rb = [bool(x["test_solved"]) for x in by_arm_split[(b, split)]]
        bo = sum(1 for x, y in zip(ra, rb) if x and not y)
        co = sum(1 for x, y in zip(ra, rb) if not x and y)
        return bo, co, exact_mcnemar_p(bo, co)

    for label, a, b, split, node in [
        ("H_A", "ANTHROPIC", "EVO", "sealed_in", rep["hypotheses"]["H_A_improver_quality"]["contrast"]),
        ("H_B", "G1", "G0", "sealed_in", rep["hypotheses"]["H_B_improver_on_improver"]["contrast"]),
        ("H_C", "G2", "G1", "sealed_in", rep["hypotheses"]["H_C_multigen_g2_over_g1"]["contrast"]),
        ("H_E", "G1", "G0", "sealed_unseen", rep["hypotheses"]["H_E_unseen_generalization"]["g1_vs_g0_unseen"]),
    ]:
        bo, co, p = recompute_mc(a, b, split)
        chk(f"mcnemar:{label}", bo == node["a_only"] and co == node["b_only"] and math.isclose(p, node["p_two_sided"], rel_tol=1e-9))

    out = {"ok": len(fails) == 0, "checks": checks, "failures": fails, "verdict": rep["verdict"], "spent_usd_conservative": round(total_cons, 6)}
    print(json.dumps(out, indent=2))
    return 0 if not fails else 1

if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")))
