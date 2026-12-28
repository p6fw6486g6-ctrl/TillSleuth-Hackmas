# Guest build and source parity

The original source baseline is TillSleuth RC2, SHA-256 91babb315cb777b7ba9af0c92b5aa36dbfa941f540169e64693a77dd1f07f9da. Keep the operational Sprite, its authentication policy and all connector grants private and unchanged. No public endpoint or commit has been created by this build.

## Reproduce from source

Use Python 3.12 in a fresh extraction. The repository root is the contents of TillSleuth. The exact source allowlist is the sorted MANIFEST.sha256 plus MANIFEST.sha256 itself. Keep LF bytes. Verify before running any local owner service.

    sha256sum -c MANIFEST.sha256
    python3 -B release.py verify
    python3 -B -m unittest
    python3 -B build_guest.py
    sha256sum ../TillSleuth-RC3-Guest.zip
    python3 -m zipfile -e ../TillSleuth-RC3-Guest.zip ../guest
    python3 -B direct_check.py --snapshot ../guest/serve.py

Expected guest ZIP SHA-256 9c7c435414a90f8a0ccaaba8c33ea1aa79328dfad0292cb613df3381a5f5ea5d. Browser checks need Playwright and Chromium as described in README.md. The only deployed files are serve.py, index.html, sample.html, ui.js, data.json and layers 01 through 05. Layer 06 is owner-only. /data and /review.json share one immutable body. The download has a separate attachment header. Check route-hashes.json for all ten uncompressed HTTP body digests. The build stops on RC3 byte drift. The generated server verifies fixed assets once before listening and has no request-driven file reads. The template alone cannot serve.

## Commit parity after separate authorization

Create a clean repository from just the approved source allowlist, without prior history or generated outputs. Review the author identity separately and avoid personal email metadata. From that checkout, set COMMIT to the full reviewed commit ID. Compare the tracked paths and rebuild from its tree before linking the judge demo.

    (cut -c67- MANIFEST.sha256; echo MANIFEST.sha256) | LC_ALL=C sort > ../expected-paths
    git ls-tree -r --name-only "$COMMIT" | LC_ALL=C sort > ../tracked-paths
    diff -u ../expected-paths ../tracked-paths
    mkdir ../commit-check
    git archive "$COMMIT" | tar -x -C ../commit-check
    cd ../commit-check
    sha256sum -c MANIFEST.sha256
    python3 -B release.py build
    python3 -B build_guest.py

Compare both ZIP hashes to the approved release digests. Record the full commit, both digests, guest URL and verified route hashes in the release record. Avoid embedding the commit identifier into the payloads. No automatic publishing step is included.

## Hosting boundary

Only after authorization, provision a separate guest environment without owner files, model grants, private network grants, shell access for visitors, ambient credentials or persistent volumes. Check inherited organization grants and labels before startup. Run a single unprivileged process with read-only assets behind a managed TLS proxy. First verify privately. Supply the exact expected Host with an explicit port only if the proxy includes it.

    python3 -I -B serve.py --bind 0.0.0.0 --trusted-host "$HOST"

For local testing inside the extracted guest directory use the loopback default.

    python3 -I -B serve.py --trusted-host 127.0.0.1:8080

Only GET and HEAD on /, /sample, /ui.js, /data, /review.json and the five exact /art/ paths in route-hashes.json. No query parameters, extra slash, forwarded-host trust, directory mapping or mutable application state. The single process bounds active handlers at 16, admits 120 connections per rolling 10 seconds, limits request headers to 16 KiB and 65 lines including the request line, and applies a five-second handler deadline. Excess concurrency can close before a client reads the 503. The counters reset with the process. These controls cannot bound upstream connection floods, proxy wake-ups or total spend. Require edge rate and bandwidth limits, a verified cost ceiling and a stop condition before exposing any new guest endpoint. If those controls or isolation cannot be established, keep it private.

Check anonymous access only on the separately authorized guest host after release. Compare decoded bodies against route-hashes.json, verify attachment disposition, reject mutations and source paths, then test /sample in a clean browser. Confirm the original project still requires authentication. Stop the guest service and restore its private boundary if checks fail. The recorded decision remains a historical test on the private project. Guest playback makes no live model request.
