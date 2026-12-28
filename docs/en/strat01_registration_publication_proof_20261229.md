# STRAT01 source-only registration: GitHub repository publication chronology

**Decision: NO-GO; source-only diagnostics; real capital USD 0.** This separate offline verifier closes only a narrow repository-publication chronology evidence gap. It does not activate the prospective ledger or PR110's independent source, publication-time, receipt-authentication, fill, or cost adapters, and it does not change frozen registration/runtime/workflow bytes.

## Actually reviewed

Read-only official GitHub connector results for [PR 107](https://github.com/DashSaman/Arz/pull/107), [PR 108](https://github.com/DashSaman/Arz/pull/108), [PR 109](https://github.com/DashSaman/Arz/pull/109), [PR 110](https://github.com/DashSaman/Arz/pull/110), eight adjacent compare responses, exact per-commit content lookups, and [post-merge offline CI](https://github.com/DashSaman/Arz/actions/runs/52202495717) were retrieved and minimized into the pinned receipt. This is GitHub-reported metadata retrieved retrospectively, not an external cryptographic timestamp authority, signed market receipt, or observation of Base/DEX/Toobit. Independent GitHub retention here means independent of the local registration clock, not independent of GitHub.

- Registration's own local timestamp: 2026-12-28 01:18:27 UTC.
- PR107 server-reported create time: 01:27:34 UTC.
- PR107 server-reported merge into main: 01:28:41 UTC, **9,079 seconds before** the registered first target close (04:00 UTC).
- Exact PR107 base registration lookup returned 404; registration is recorded as a 22-line addition. The actual reviewed patch matches the exact local registration bytes.
- PR107 head e6ceab6077cad5adf5945686b440010a568667bc; merge e12ded91315e9ee93361538b2e685ffa7edfa820. Reviewed main 568ec15c61d77c38a5850591876e6036bd9a869e.
- Exact immutable commit content lookups across four PR heads and four merge commits, five protected paths each: 40 identical Git blob identities confirmed. Complete adjacent comparisons support the chain; the overall comparison's capped changed-file list is not used as continuity evidence.
- PR107 merge push job 161427313821 in run 52202495717 logs the exact checkout commit at 01:28:52.5030034 UTC and reports 1,961 offline tests (four skipped) at 01:28:58. These lines corroborate the repository chronology. PR107's pre-merge future-capture job was skipped, not treated as an observed source or as a completed paper period.

The raw review receipt's SHA-256 is `4b828017b503865cd2d4a5df52968121c090837ac3fda82e4de83aa8519301b5`. The offline verifier only accepts this independently reviewed, hardcoded receipt hash; arbitrary supplied metadata cannot select its own pin. Re-run from repository root with a new output file:

```sh
python scripts/strat01_registration_publication_proof.py --repository-root . --output /tmp/arz-publication-proof.json
python -m unittest discover -s tests -p test_strat01_registration_publication_proof.py -v
```

The expected result is published with the receipt in `reports/strat01/2026-12-29-publication-proof/`. The executable reads fixed local paths only; no network, private credentials, exchange, market data, order or funding operations are used. The output must be new; no original file is overwritten. No new proof packet may extend the reviewed current main without a new independent review and separately accepted pin.

## What remains unproved

Frozen registration's original pending classification is intentionally unchanged. The separate result is solely `REVIEWED_GITHUB_REPOSITORY_PUBLICATION_CHRONOLOGY_ONLY`. No original market publication time, independent market clock, provider authenticity, causal acquisition, execution fill or quote, actual costs, strategy profitability, paper-trading qualification, or investment authorizations are verified. No prospective days or hypothetical/actual fills are credited; P&L is null. Do not equate this date with the start of validated paper trading. Live deployment remains disabled. No funding or trading until separate applicable evidence and approvals are verified.

This change is seven new evidence/test/documentation files, with no modification to strategy, runtime, scheduler, workflow, existing registration ledger, or prior authorization logic. An independently obtained source-specific trust adapter, actual permitted evidence acquisition, costs, and separately qualified prospective evaluation remain necessary.
