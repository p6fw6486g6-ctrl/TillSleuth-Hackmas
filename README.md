# TillSleuth • Monthly P&L for Ice Cream Chains
RC3 • V2 layered art • Synthetic demonstration

A small chain owner can reconcile delivery deposits, inspect the store close and approve a supplier classification that applies to later months. All financial inputs are fictional. See JUDGE.md for the 80-second demonstration.

## Quick start

Use Python 3.12. The app runs directly from the extracted TillSleuth directory with standard-library SQLite and no compilation or package installation.

    python3 -B release.py verify
    python3 -B app.py --guest

Open http://127.0.0.1:8372/sample for direct read-only playback or / for the introduction. Stop with Ctrl+C. For the private, interactive owner demonstration use a separate terminal in this directory.

    python3 -B app.py

Open http://127.0.0.1:8371/ and choose Open sample close. Local owner mode trusts users of the machine. Keep it on a private computer. It persists case.sqlite in the working directory. Reopen & revoke rule restores the pending state while retaining decision history. Guest mode reads no owner database. PARITY.md describes the isolated guest-only proxy backend. No deployment is needed.

## Verify and rebuild

Verify the ZIP against the independently supplied SHA-256 before extracting. On Linux run the first command beside the ZIP, then the remaining commands inside the extracted TillSleuth directory.

    sha256sum TillSleuth-RC3-Source.zip
    sha256sum -c MANIFEST.sha256
    python3 -B release.py verify
    python3 -B release.py build

The Python verifier compares the sorted manifest to every allowlisted payload and rejects unlisted manifest entries or duplicate file contents. The manifest excludes itself. Build creates ../TillSleuth-RC3-Source-rebuilt.zip with fixed metadata from only those files plus the manifest. Local runtime files never enter the build. The uncompressed ZIP is intentional for repeatable bytes. A digest checks integrity only when compared with a trusted copy.

## Test

    python3 -B -m unittest -v
    python3 -B manifest_check.py < source-manifest.json
    python3 -B direct_check.py
    python3 -B browser_check.py
    python3 -B browser_check.py --service

The first two commands need only Python. Browser checks additionally need Playwright for Python with a compatible Chromium, or TEST_BROWSER pointing to its executable. Run sequentially with loopback port 8080 free. They use disposable data and reduced motion. Scope tests exercise changed label, store and schema. The restart test reopens the SQLite file and checks stale decisions.

## What the evidence establishes

- recorded-test.json contains redacted operator-supplied evidence from a private Fly Sprite run through its native Gemini connector. One synthetic October invoice classification took 651 ms in that run. Scope and request hashes reproduce offline. The response hash is supplied and unsigned. The raw response is excluded.
- The deterministic November comparison uses the same nine rows twice. Required label reviews fall from one to zero. Both runs use zero model calls. The recorded October call is a separate observation. No inference cost, token savings, recoveries or performance benchmark are claimed.
- Owner approval is separate from the recording. It is scoped to store, currency, vendor, source, exact label, schema, version, effective month and reviewed evidence. Guests only preview the effect. Neither preview nor a held close earns a cherry. Export review pack for the normalized rows, hashes, decisions and separate scenarios.
- VALIDATION.md summarizes synthetic USD checks. SHA256SUMS freezes statements.json and answers.json. The fixture authoring file freeze.py is provenance only. The ledger never loads the expected answers. Amounts use integer cents. Net sales exclude supplied tax. Cost of goods uses opening inventory plus purchases and signed credits less ending inventory. Payroll includes employer burden. Rent is fixed and the synthetic contract charges 5% of net sales rounded half up.
- test_fee_basis.py is a standalone CAD ingestion specification. Gross C$10,000 less C$400 and an evidenced net C$9,600 both yield C$9,600 before other costs. Unknown basis or mismatched charges hold. This contribution defines neither HQ Net Sales nor the royalty base.

## Limits

One normalized monthly statement per source except deposits, one learnable rule, bundled fixtures only. No real-source ingestion, verified operator identity in local owner mode, signed audit store, payments or submissions. The CLI in OPERATOR.md is separate from the browser. Never use it for playback. The read-only service has no live inference route. Six supplied transparent PNG layers show a mint chip detective and Mr. Chill in a glass sundae. The cherry requires an active owner approval applied to a complete report with no issues and an integer profit. Guests never receive the cherry asset.

## Candidate notes

RC3 replaces the RC2 illustration with the six unchanged V2 layers registered at 1200 × 952. Both glass layers are always present. The developer-supplied preview composite is excluded. The ledger, evidence JSON and fee-basis regression remain unchanged. It retains the frozen inputs, original recorded receipt and private operator gating. No deployed state is included.

## Demonstration materials

JUDGE.md contains the timed walkthrough. SUBMISSION.md is draft text for the competition. The browser walkthrough uses no external dependencies at runtime. This source package includes private development utilities and must never be served as a directory. For a future public preview, isolate a read-only snapshot as described in PARITY.md.

## Isolated guest build

Run python3 -B build_guest.py in this directory. Verify the resulting ZIP and its ten routes as described in PARITY.md. Only that ZIP is suitable for isolated guest hosting. The source repository includes local owner and operator development code. Do not deploy the repository. The source manifest enumerates every repository file except itself.
