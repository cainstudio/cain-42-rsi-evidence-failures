#!/usr/bin/env python3
"""KSR-26 standalone offline verifier (stdlib only; imports no CAIN code).

Usage: python3 -I verify_ksr26_offline.py [bundle_dir]
Recomputes every arm mean, every paired contrast (mean, sd, MDE80, one-sided p via an
exact Student-t CDF), every RSD-1 decision, the Holm correction, charged parity, salt
commitments, the API ledger (cap, 0 truncations), the AST guard on each miner, and the
signed manifest (Ed25519 via `cryptography` if installed).
"""
import ast, hashlib, json, math, sys
from pathlib import Path

B = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
ok_n = fail_n = 0


def check(name, cond, detail=""):
    global ok_n, fail_n
    if cond:
        ok_n += 1
    else:
        fail_n += 1
        print("FAIL", name, detail)


def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300); h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(c) > 1e-300 else 1e300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(c) > 1e-300 else 1e300
        de = d * c; h *= de
        if abs(de - 1) < 1e-15:
            break
    return h


def ibeta(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    return bt * betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - bt * betacf(b, a, 1 - x) / b


def t_sf(t, df):
    x = df / (df + t * t)
    p = 0.5 * ibeta(df / 2, 0.5, x)
    return p if t > 0 else 1 - p


def paired(d):
    n = len(d); m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
    if sd < 1e-12:
        return m, sd, (0.0 if m > 0 else 1.0), 0.0
    return m, sd, t_sf(m / (sd / math.sqrt(n)), n - 1), (1.96 + 0.8416) * sd / math.sqrt(n)


def decide(m, p, mde, sesoi):
    if p < 0.05:
        if m >= sesoi: return "CONFIRMED_DECISION_GRADE" if mde <= sesoi else "CONFIRMED_UNDERPOWERED"
        return "NEGATIVE" if m < 0 else "SIGNIFICANT_BELOW_SESOI"
    return "UNDERPOWERED" if mde > sesoi else "INFORMATIVE_NULL"


rep = json.loads((B / "KSR26_RESULTS.json").read_text())
rows = json.loads((B / "KSR26_ROWS.json").read_text())
fr = json.loads((B / "KSR26_FREEZE.json").read_text())
gen = json.loads((B / "KSR26_GENERATION.json").read_text())

check("freeze_sha", hashlib.sha256((B / "KSR26_FREEZE.json").read_bytes()).hexdigest() == rep["freeze_sha256"])
check("prereg_sha", hashlib.sha256(json.dumps(fr["prereg"], sort_keys=True).encode()).hexdigest() == fr["prereg_sha256"])
check("salt_commitments", [hashlib.sha256(s.encode()).hexdigest() for s in rep["salts_revealed"]] == fr["salt_commitments"])
salts, W = rep["salts_revealed"], fr["prereg"]["worlds_per_salt"]
idx = {(r["salt"], r["world_id"], r["arm"]): r for r in rows}
for a in fr["prereg"]["arms"]:
    rs = [r for r in rows if r["arm"] == a]
    check(f"rows_{a}", len(rs) == len(salts) * W)
    for k, f in (("primary", "sealed_primary"), ("depth2", "sealed_depth2"), ("depth3", "sealed_depth3"), ("transfer", "sealed_transfer")):
        check(f"mean_{a}_{k}", abs(sum(r[f] for r in rs) / len(rs) - rep["arms"][a][k]) < 1e-5)
check("parity", all(r["charged_evals"] == (2240 if r["arm"] == "FROZEN_2X" else 1120) for r in rows))
check("sandboxed", all(r.get("executed_in") == "bwrap --unshare-all" for r in rows if r["arm"].startswith("CL_G")))
fin = rep["final_gen"]
best = max(gen["generations"], key=lambda e: (e["pilot"]["mean"], e["gen"]))["gen"]
check("selection_rule", fin == best == gen["final_gen"])
check("final_copy", all(idx[(s, w, "CL_FINAL")]["sealed_depth3"] == idx[(s, w, f"CL_G{fin}")]["sealed_depth3"] for s in salts for w in range(W)))

stats = []
for h in rep["hypotheses"]:
    a, b = [x.strip() for x in h["contrast"].split("-")]
    d = [idx[(s, w, a)][h["endpoint"]] - idx[(s, w, b)][h["endpoint"]] for s in salts for w in range(W)]
    m, sd, p, mde = paired(d)
    check(f"{h['id']}_mean", abs(m - h["stats"]["mean"]) < 1e-5)
    check(f"{h['id']}_mde", abs(mde - h["stats"]["mde80"]) < 1e-4)
    check(f"{h['id']}_p", abs(p - h["stats"]["p_one_sided"]) < 1e-6 or (p < 1e-12 and h["stats"]["p_one_sided"] < 1e-12))
    stats.append((h, m, p, mde))
tested = [x for x in stats if x[0].get("direction") != "non_inferior"]
order = sorted(range(len(tested)), key=lambda i: tested[i][2]); prev = 0.0; adj = [1.0] * len(tested)
for rank, i in enumerate(order):
    prev = max(prev, min(1.0, tested[i][2] * (len(tested) - rank))); adj[i] = prev
for (h, m, p, mde), pa in zip(tested, adj):
    st = decide(m, p, mde, h["sesoi"])
    if st.startswith("CONFIRMED") and pa >= 0.05:
        st = decide(m, pa, mde, h["sesoi"])
    check(f"{h['id']}_status", st == h["status"], f"{st} vs {h['status']}")
for h, m, p, mde in stats:
    if h.get("direction") == "non_inferior":
        n = len(salts) * W
        sd = mde * math.sqrt(n) / 2.8016
        lo = m - 1.979 * sd / math.sqrt(n)
        check(f"{h['id']}_noninf", (lo > -h["sesoi"]) == (h["status"] == "CONFIRMED_NONINFERIOR"))

calls = [json.loads(l) for l in (B / "KSR26_API_CALLS.jsonl").read_text().splitlines() if l.strip()]
check("api_cap", sum(c["cost_usd"] for c in calls) <= fr["prereg"]["api_hard_cap_usd"])
check("api_no_truncation", all(c["stop_reason"] == "end_turn" for c in calls))
BAD = {"regime", "depth_class", "family", "task_id", "sealed", "eval", "exec", "compile", "open", "__import__",
       "getattr", "setattr", "globals", "locals", "vars", "os", "sys", "subprocess", "socket"}
for e in gen["generations"]:
    t = ast.parse(e["code"])
    names = {n.id for n in ast.walk(t) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(t) if isinstance(n, ast.Attribute)}
    imps = {a.name.split(".")[0] for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names}
    check(f"guard_g{e['gen']}", not (names & BAD) and imps <= {"numpy"} and not any(x.startswith("__") for x in names))
    p = B / f"KSR26_MINER_G{e['gen']}.py"
    check(f"miner_file_g{e['gen']}", p.read_text().strip() == e["code"].strip())

man = B / "MANIFEST.json"
if man.exists():
    m = json.loads(man.read_text())
    for f, h in m["files"].items():
        check(f"hash_{f}", hashlib.sha256((B / f).read_bytes()).hexdigest() == h)
    layer = [hashlib.sha256(b"\x00" + f"{k}:{v}".encode()).digest() for k, v in sorted(m["files"].items())]
    while len(layer) > 1:
        layer = [hashlib.sha256(b"\x01" + layer[i] + layer[i + 1]).digest() if i + 1 < len(layer) else layer[i]
                 for i in range(0, len(layer), 2)]
    root = layer[0].hex()
    check("merkle", root == (B / "MERKLE_ROOT.txt").read_text().strip())
    sig = json.loads((B / "SIGNATURE.json").read_text())
    msha = hashlib.sha256(man.read_bytes()).hexdigest()
    check("sig_binding", sig["merkle_root"] == root and sig["manifest_sha256"] == msha)
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(sig["public_key_hex"])).verify(
            bytes.fromhex(sig["signature_hex"]), f"{sig['bundle_name']}:{root}:{msha}".encode())
        check("signature", True)
    except ImportError:
        pass
    except Exception as e:
        check("signature", False, str(e))

print(f"KSR-26 offline verifier: {ok_n}/{ok_n + fail_n} checks pass")
sys.exit(1 if fail_n else 0)
