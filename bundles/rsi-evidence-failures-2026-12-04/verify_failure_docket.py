#!/usr/bin/env python3
"""Verify the failure docket (record-level). Imports no CAIN code."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    fails = []

    def check(name, cond, detail=""):
        print(("PASS  " if cond else "FAIL  ") + name + (f"  [{detail}]" if detail and not cond else ""))
        if not cond:
            fails.append(name)

    audit = json.loads((root / "AUDIT.json").read_text())
    b = audit["bundles"]
    # genesis: the recorded mismatch is real
    d = root / "bundles/genesis-omega3-rsi-2026-11-29"
    actual = hashlib.sha256((d / "GENESIS_OMEGA3_PREREGISTRATION.json").read_bytes()).hexdigest()
    check("genesis prereg hash recomputes", actual == b["genesis-omega3"]["prereg_actual"])
    check("genesis is recorded as a mismatch", b["genesis-omega3"]["prereg_matches"] is False)
    check("genesis classification", b["genesis-omega3"]["failure_class"] == "INTEGRITY_MISMATCH")
    # ksr23r: manifest coverage
    d = root / "bundles/ksr23r-correction-2026-12-02"
    man = json.loads((d / "MANIFEST.json").read_text())
    declared = len(man.get("files") or {})
    scope = {p.name for p in d.iterdir() if p.is_file()} - {"MANIFEST.json", "MERKLE_ROOT.txt", "SIGNATURE.json"}
    check("ksr23r declared count", declared == b["ksr23r-correction"]["declared"], str(declared))
    check("ksr23r scope count", len(scope) == b["ksr23r-correction"]["present_scope"], str(len(scope)))
    check("ksr23r extras match", sorted(scope - set((man.get("files") or {}).keys())) == b["ksr23r-correction"]["post_manifest_files"])
    check("ksr23r Merkle is recorded as passing", b["ksr23r-correction"]["merkle_verifier"] == "PASSED")
    # ksr26: withdrawal note
    d = root / "bundles/ksr26-model-invented-miners-2026-12-02"
    note = (d / "WITHDRAWN_SOURCE.txt").read_text()
    check("ksr26 withdrawal note present", "Withdrawn" in note or "withdrawn" in note)
    check("ksr26 classification", b["ksr26-model-invented-miners"]["failure_class"] == "NOT_REVERIFIABLE_SOURCE_WITHDRAWN")

    man = json.loads((root / "MANIFEST.json").read_text())
    for f, h in man["files"].items():
        check("manifest " + f, hashlib.sha256((root / f).read_bytes()).hexdigest() == h)
    leaves = [hashlib.sha256((f + ":" + h).encode()).hexdigest() for f, h in sorted(man["files"].items())]
    while len(leaves) > 1:
        if len(leaves) % 2:
            leaves.append(leaves[-1])
        leaves = [hashlib.sha256((leaves[i] + leaves[i + 1]).encode()).hexdigest() for i in range(0, len(leaves), 2)]
    check("merkle root", (root / "MERKLE_ROOT.txt").read_text().strip() == leaves[0])
    print(f"\n{len(fails)} failure(s)\nRESULT:", "PASS" if not fails else "FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
