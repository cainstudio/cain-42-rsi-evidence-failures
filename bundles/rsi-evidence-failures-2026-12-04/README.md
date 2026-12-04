# RSI evidence failure docket — 2026-12-04

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**

Three evidence bundles failed their own verifier in the deep audit. They are published here
**as failures**, not as verified evidence, because a failure that is explained is evidence and
a failure that is hidden is not.

| bundle | class | what actually happened | what is still true |
|---|---|---|---|
| `genesis-omega3-rsi-2026-11-29` | **INTEGRITY_MISMATCH** | the preregistration hash is `81830d9f…` but the manifest declares `df576394…`, and the Merkle root fails | the verifier's own report is preserved; nothing is claimed as verified |
| `ksr23r-correction-2026-12-02` | **MANIFEST_COVERAGE** | the manifest covers 15 files, the verifier's scope has 18; 3 files were appended after the manifest | the Merkle root and the Ed25519 signature **do verify**; the core record is intact |
| `ksr26-model-invented-miners-2026-12-02` | **NOT_REVERIFIABLE_SOURCE_WITHDRAWN** | the verifier re-reads miner source files withdrawn under the IP rule (KSR-26 seal OMEGA-000001656 was DENIED) | the withdrawal note and the record are preserved; it cannot be re-executed from this bundle |

No file was edited, repaired or re-signed to make a verifier pass. The failures are the finding.

## Verify this docket

```bash
python3 verify_failure_docket.py .
```

It recomputes the genesis prereg hash mismatch, the ksr23r scope/coverage counts and the
ksr26 withdrawal note, then checks this docket's manifest and Merkle root.
