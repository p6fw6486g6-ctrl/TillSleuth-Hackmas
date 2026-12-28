# Gemini private operator check

This release enables only the Gemini CLI behind two mandatory confirmations. Legacy OpenRouter support is disabled and has no CLI path. No automatic provider or model fallback exists. Neither web server imports the inference module. Restrict shell access to the owner and keep the guest environment separate from connector grants.

## Preconditions for a later authorized check

Use a private authenticated owner shell on Sprites 2 only after verifying approval, a no-billing Google project, exact model eligibility, remaining quota, hosting limits and a native Gemini connector scoped to the intended Sprite. Check its upstream origin and method policy. Google lists standard gemini-3.1-flash-lite input and output as free on the free tier. This code cannot independently verify the owner's account, pricing or Google project. Do not proceed on uncertainty.

The only allowed provider operation is POST /v1beta/models/gemini-3.1-flash-lite:generateContent. The gateway must inject credentials. Never pass a key, paste discovery output into code or supply an external URL. Check the exact non-secret internal path of connector.gateway_base_url for the intended connector. The operator command verifies it against sprite-env connectors find gemini. Only simple paths under http://sprite.internal/v1/gateway/ are supported. Other formats, including alternative provider prefixes, need review. Discovery runs only /.sprite/bin/sprite-env with a restricted child environment. A held receipt may include a diagnostic code. discovery_executable_missing indicates a missing binary. connector_not_connected_or_pin_mismatch indicates a failed identity check. HTTP codes describe gateway responses. No command output or provider error text is returned.

For a later authorized run only, replace VERIFIED_PATH with the verified internal path segment.

    python3 -B owner_agent.py --owner-live-free-once --gemini-no-billing-verified --gateway-path /v1/gateway/VERIFIED_PATH

At most one request per invocation. No redirect or retry. A timeout may leave the upstream outcome unknown. Do not automatically repeat it.

## Evidence and result

The prompt contains only a synthetic label, evidence ID and digest of a scoped rule bound to the original review. Local code checks the pinned fixture, payout, inventory cost and hypothetical profit before discovery. No amounts, bank data, payroll or credentials enter the prompt. One JSON candidate of up to 512 output tokens is requested. Only an exact typed inventory_purchase answer for that evidence and digest produces an owner-review proposal. Missing, truncated, blocked, mismatched or needs_review answers hold. A supplied modelVersion must exactly equal the pin, so a new version suffix could require manual review.

The CLI returns a separate JSON receipt. Exit 0 means owner review required. Exit 2 means held. No approval or SQLite writes occur. Compare the proposed rule to the private invoice before any separate decision. Browser packs include only a pinned redacted historical example. New CLI output is never imported automatically.

model_attempts counts attempted gateway POSTs. model_calls counts received single-candidate content envelopes before category validation. elapsed_ms covers the gateway round trip and parsing. The discovery timeout is four seconds and socket timeout is twelve seconds per blocking operation. Explicit stubs report simulated, zero model calls and no latency. Transport mocks exercise counters only. The recorded 651 ms is one historical observation. No ongoing availability, cost, accuracy or latency guarantee follows from it.

[Google model pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite) · [Google generateContent](https://ai.google.dev/api/generate-content) · [Fly connector discovery](https://docs.fly.io/sprites/sprites-2/connectors)

## Optional GitHub proof of source integrity

Design only. No GitHub access, deployment or publication has occurred. If separately authorized later, put source-manifest.json alone in a dedicated synthetic fixture repository. Pin the reviewed commit SHA. Restrict the native GitHub connector to that repository with Contents read-only and allow only one GET to the specific manifest path. Use sprite-env connectors find github, verify the selected account and internal gateway base, and request the following relative path with Accept application/vnd.github.raw+json.

    /repos/OWNER/REPO/contents/source-manifest.json?ref=FULL_COMMIT_SHA

Replace placeholders only from trusted deployment configuration. Reject redirects, non-200 responses and bodies over 1024 bytes. Pass raw bytes to manifest_check.py. Require a matched receipt before processing that batch and record the commit and manifest hash separately. A mismatch holds import. The verifier performs no network operations and does not prove a connector ran. The current browser does not enforce this optional preflight. This is a possible read-only connector demonstration subject to contest verification.

Local verifier test only

    python3 -B manifest_check.py < source-manifest.json

[GitHub repository contents API](https://docs.github.com/en/rest/repos/contents#get-repository-content)
