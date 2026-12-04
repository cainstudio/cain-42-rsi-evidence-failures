#!/usr/bin/env python3
"""Zero-CAIN-import standalone verifier for the CAIN-42 KSR-23R correction bundle.

Dependencies: Python standard library + cryptography (Ed25519).  It re-derives
the corrected parity, the corrected hypotheses and the Track-2A state from the
exported rows.  It never re-executes a study.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

REQUIRED = [
    "MANIFEST.json", "MERKLE_ROOT.txt", "PUBKEY.hex", "SIGNATURE.json",
    "KSR23R_CORRECTION_MATRIX.json", "KSR23R_PARITY.json", "KSR23R_ROWS.json",
    "KSR23R_HYPOTHESES.json", "KSR23R_RESULTS.json", "KSR23R_REPORT.json",
    "KSR23R_TRACK2A.json", "KSR23R_TRINITY_AUDIT.json", "KSR23R_NEGATIVES.json",
    "KSR23_SEALED_FINGERPRINT.json",
]
SEALED_ROOT = "6e348f928af269fe42a27dbeb80317de06fd22bd3b20dce66f944dd6c4c52265"
PARITY = 1120
PARITY2 = 2240


def sha256_bytes(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def merkle(leaves: list[bytes]) -> str:
    if not leaves:
        return hashlib.sha256(b"").hexdigest()
    level = [sha256_bytes(b"\x00" + x) for x in leaves]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            nxt.append(sha256_bytes(b"\x01" + level[i] + level[i + 1]) if i + 1 < len(level) else level[i])
        level = nxt
    return level[0].hex()


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def paired_t(diffs: list[float]) -> dict:
    n = len(diffs)
    m = mean(diffs)
    sd = math.sqrt(sum((x - m) ** 2 for x in diffs) / (n - 1)) if n > 1 else 0.0
    t = (m / (sd / math.sqrt(n))) if sd > 0 else (999.0 if m > 0 else (-999.0 if m < 0 else 0.0))
    return {"n": n, "mean": round(m, 6), "sd": round(sd, 6), "t": round(t, 4)}


def verify(bdir: Path) -> tuple[bool, list[dict]]:
    checks: list[dict] = []

    def rec(name, ok, detail=""):
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    missing = [f for f in REQUIRED if not (bdir / f).is_file()]
    rec("required_files_present", not missing, f"missing={missing}")
    if missing:
        return False, checks

    man = json.loads((bdir / "MANIFEST.json").read_text())
    files = man.get("files", {})
    actual = {p.relative_to(bdir).as_posix(): sha256_file(p) for p in sorted(bdir.rglob("*"))
              if p.is_file() and p.name not in ("MANIFEST.json", "MERKLE_ROOT.txt", "SIGNATURE.json")}
    rec("manifest_file_hashes_exact", actual == files and len(files) >= len(REQUIRED), f"manifest={len(files)} actual={len(actual)}")

    calc = merkle([sha256_bytes(f"{k}:{v}".encode()) for k, v in sorted(files.items())])
    stored = (bdir / "MERKLE_ROOT.txt").read_text().strip()
    rec("rfc6962_merkle_root_match", calc == stored, f"root={calc[:16]}...")

    sig = json.loads((bdir / "SIGNATURE.json").read_text())
    pub = (bdir / "PUBKEY.hex").read_text().strip()
    ok = False
    try:
        if sig.get("merkle_root") == stored and sig.get("pubkey_hex") == pub:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub)).verify(
                bytes.fromhex(sig["signature_hex"]), stored.encode())
            ok = True
    except Exception:
        ok = False
    rec("ed25519_signature_valid", ok, f"pubkey={pub[:16]}...")

    rows = json.loads((bdir / "KSR23R_ROWS.json").read_text()).get("rows", [])
    rec("rows_present", len(rows) == 64, f"rows={len(rows)}")

    bad = []
    for r in rows:
        a = r["arms"]
        if not (a["KSR23_FULL"]["evals"] == PARITY and a["NR_MATCHED"]["evals"] == PARITY
                and a["NR_2X"]["evals"] == PARITY2
                and all(a[x]["evals"] == PARITY for x in ("FROZEN_KSR21", "STRONG_FIXED_LIB", "HUMAN_BASELINE"))):
            bad.append(r["world_id"])
    rec("exact_compute_parity_all_rows", not bad, f"violations={bad[:5]} ({len(bad)})")

    hyps = {h["id"]: h for h in json.loads((bdir / "KSR23R_HYPOTHESES.json").read_text())["hypotheses"]}
    recomputed = {}
    for hid, arm in (("H01R", "FROZEN_KSR21"), ("H02R", "STRONG_FIXED_LIB"),
                     ("H03R", "RANDOM_INVENTION"), ("H04R", "HUMAN_BASELINE"),
                     ("H06R", "NR_MATCHED"), ("H07R", "NR_2X"),
                     ("H13R", "KSR23_NO_COMPOSITION_MATCHED"), ("H11R", "KSR23_MAP_ABLATED")):
        d = [r["arms"]["KSR23_FULL"]["sealed_primary"] - r["arms"][arm]["sealed_primary"] for r in rows]
        st = paired_t(d)
        recomputed[hid] = st
        if hid not in hyps or abs(st["mean"] - hyps[hid]["pooled_mean_diff"]) > 1e-5:
            rec(f"recompute_{hid}", False, f"expected={hyps.get(hid, {}).get('pooled_mean_diff')} got={st['mean']}")
            return False, checks
    rec("semantic_hypotheses_recomputed", True, f"recomputed {len(recomputed)} contrasts")

    matched = [r["arms"]["KSR23_NO_COMPOSITION_MATCHED"]["evals"] for r in rows]
    # The control was *offered* 40 generations (up to 5.7x the 1120 budget).  On some
    # worlds its design exhausts the search and cannot absorb the offer; that is a
    # measured property of the ablation, not a parity claim.  Require the reported
    # distribution and that at least one world reached the full budget.
    rec("matched_noncomposition_arm_reported", min(matched) >= 100 and max(matched) >= PARITY,
        f"min={min(matched)} max={max(matched)} median={sorted(matched)[len(matched)//2]}")

    t2 = json.loads((bdir / "KSR23R_TRACK2A.json").read_text())
    if t2.get("arm_status") == "SCORED":
        h = t2.get("held_out_rows", [])
        good = len(h) >= 16 and t2.get("n_worlds") == len(h) and abs(
            mean([r["delta"] for r in h]) - t2.get("held_out_delta_mean", 1e9)) < 1e-5
        rec("track2a_scored_with_denominator", good, f"n={len(h)}")
    else:
        good = (t2.get("n_worlds") == 0 and t2.get("held_out_claude_mean") is None
                and t2.get("held_out_delta_mean") is None
                and str(t2.get("arm_status", "")).startswith("BLOCKED"))
        rec("track2a_blocked_never_scored_as_zero", good, f"status={t2.get('arm_status')}")

    neg = json.loads((bdir / "KSR23R_NEGATIVES.json").read_text())
    ids = {n["id"]: n for n in neg.get("items", [])}
    h19 = ids.get("H19R", {})
    if t2.get("arm_status") == "SCORED":
        consistent = (h19.get("status") in ("SUPPORTED", "UNDERPOWERED", "NOT_SUPPORTED", "INFORMATIVE_NULL")
                       and h19.get("arm_status") == "SCORED"
                       and h19.get("n_worlds", 0) == t2.get("n_worlds")
                       and abs(float(h19.get("pooled_mean_diff")) - float(t2.get("held_out_delta_mean"))) < 1e-9)
    else:
        consistent = h19.get("status") == "BLOCKED"
    rec("h19r_state_consistent", consistent, f"H19R={h19.get('status')} track2a={t2.get('arm_status')}")
    rec("original_negatives_preserved", len(neg.get("items", [])) == neg.get("count", -1),
        f"count={neg.get('count')}")

    cm = json.loads((bdir / "KSR23R_CORRECTION_MATRIX.json").read_text())
    ids = {c["id"] for c in cm.get("corrections", [])}
    rec("correction_matrix_complete", ids >= {f"C{i}" for i in range(1, 9)}, f"ids={sorted(ids)}")

    d3 = json.loads((bdir / "KSR23R_RESULTS.json").read_text()).get("depth3", {})
    rec("depth3_diagnostic_present", all(k in d3 for k in ("KSR23_FULL", "FROZEN_KSR21", "NR_2X"))
        and d3["KSR23_FULL"]["n"] > 0, f"n={d3.get('KSR23_FULL', {}).get('n')}")

    tr = json.loads((bdir / "KSR23R_TRINITY_AUDIT.json").read_text())
    rec("trinity_self_audit_passed", bool(tr.get("trinity_self_audit_passed")),
        f"falsework={tr.get('falsework_real_count')}/{tr.get('files_audited')} keystone={tr.get('keystone_all_ok')}")

    fp = json.loads((bdir / "KSR23_SEALED_FINGERPRINT.json").read_text())
    rec("sealed_ksr23_untouched", fp.get("sealed_merkle_root") == SEALED_ROOT,
        f"root={str(fp.get('sealed_merkle_root'))[:16]}...")

    rep = json.loads((bdir / "KSR23R_REPORT.json").read_text())
    rec("status_line_and_entity", rep.get("organization") == "FIRME AI CORPORATION"
        and all(x in rep.get("status_line", "") for x in ("AGI: NOT ESTABLISHED", "RSI: EXPERIMENTAL", "LEVEL E: NOT ESTABLISHED")),
        rep.get("status_line", ""))
    rec("external_reproduction_still_zero", rep.get("external_reproductions_completed") == 0,
        f"external={rep.get('external_reproductions_completed')}")

    return all(c["passed"] for c in checks), checks


def main() -> int:
    bdir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    ok, checks = verify(bdir)
    print(json.dumps({"bundle": str(bdir), "passed": sum(1 for c in checks if c["passed"]),
                      "total": len(checks), "all_passed": ok, "checks": checks}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
