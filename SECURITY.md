# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :---: |
| `0.1.x` (`main`) | Yes |

## Privacy & Zero-PII Telemetry

`hk-rules-mcp` operates as stateless, zero-PII public infrastructure:

- **Zero Payload & Zero Application IP Retention**: Application telemetry (`TelemetryStore`) maintains aggregate zero-PII in-memory counters at `GET /v1/telemetry/summary` (total calls, per-tool counts, allowlisted `roadmap.json` candidate-slug misses, `unmapped_unknown_calls`, rate-limit counters, and statutory trap-warning flags) and emits structured JSON event logs to `stderr` (including `verification_tier`, `regime_applied`, and `latency_ms`). Property prices, incomes, dates, draft claims, and raw client IP addresses are never stored or logged by `TelemetryStore`, rate-limit buckets hash client IPs with an ephemeral in-memory random salt, and Uvicorn HTTP socket access logs are disabled by default (`HK_RULES_ACCESS_LOG=0`, opt in via `HK_RULES_ACCESS_LOG=1`). While the `hk-rules-mcp` application process neither stores nor logs payload values or raw client IPs, managed cloud ingress platforms (such as Google Cloud Run's `run.googleapis.com/requests` platform logs) still record standard HTTP transport metadata including client IPs under the cloud project's log-retention policy.
- **Allowlisted Candidate-Slug Telemetry & Opt-Out**: Unrecognized tool names in demand telemetry (`unknown_tools_top`, capped at `64` keys) are recorded **only** if they match a pre-registered `roadmap.json` candidate slug (`REGISTERED_CANDIDATE_SLUGS`); every other unrecognized or client-supplied tool name increments the aggregate integer counter `unmapped_unknown_calls` and logs `"__unmapped__"` to `stderr` without retaining the caller string. Structured JSON event logging to `stderr` defaults to off on `stdio` and can be disabled on HTTP via `HK_RULES_TELEMETRY=0`, while aggregate zero-PII in-memory counters remain served at `GET /v1/telemetry/summary`.

## Runtime, Proxy & Supply-Chain Hardening

- **Request, Type & Rate-Limit Bounds**: Both HTTP and `stdio` transports enforce a `64 KB` payload ceiling (`413` over HTTP, `-32600` over `stdio`), a `32`-level JSON nesting depth ceiling (`400` / `-32700`), and Python integer-string-digit protection (`400` / `-32700` without crashing `stdio`). HTTP endpoints additionally enforce bounded JSON-RPC batches (`1..20`, charged per batch item), a `4,096`-key sliding-window rate limiter (`HK_RULES_RATE_LIMIT_RPM=60` default, IPv6 `/64` prefix normalization, `GET /health` exempt), bounded list lengths (`maxItems` + `MAX_*`), and strict integer/boolean/enum/ISO-date validators rejecting float truncation and `bool`-as-`int` confusion.
- **Reverse-Proxy Client IP & Discovery Manifest Handling**: `HK_RULES_TRUST_XFF` defaults to `0` (ignoring `X-Forwarded-For` to prevent header spoofing on direct deployments). Setting `HK_RULES_TRUST_XFF=1` extracts and validates the `HK_RULES_TRUSTED_PROXY_HOPS`-th entry from the right of `X-Forwarded-For` (default `1` for Google Cloud Run's rightmost appended hop; set `HK_RULES_TRUSTED_PROXY_HOPS=2+` behind multi-hop proxies, falling back to `request.client.host` if malformed). `GET /.well-known/mcp.json` honors only validated `https://` `HK_RULES_PUBLIC_URL` overrides or direct `localhost` / `127.0.0.1` loopback requests, and omits `remotes` for non-loopback requests when `HK_RULES_PUBLIC_URL` is unset or invalid (avoiding reflecting untrusted `Host` / `X-Forwarded-Proto` headers or pointing self-hosted discovery clients at the hosted endpoint).
- **Container & CI Supply Chain**: Production containers run as non-root UID `10001` with `--require-hashes` pinned dependencies (`requirements.lock`; `uvx`/PyPI resolves `pyproject.toml`), FastAPI docs disabled (`404`), zero `subprocess` imports in `hk_rules_mcp/`, and `40`-character commit-SHA pinning across all GitHub Actions workflows.

## Reporting a Vulnerability

- **Statutory math bugs or new Gazette amendments**: Please open a normal public issue using the **Statutory Calculation Bug or Gazette Amendment Update** template — those are domain updates, not security vulnerabilities.
- **Security vulnerabilities**: Please **do not** open a public issue. Report privately via **[GitHub Private Vulnerability Reporting](https://github.com/DUCKJAIII/hk-rules-mcp/security/advisories/new)** with:
  1. Affected endpoint, MCP tool, or workflow file.
  2. Minimal reproduction payload or proof of concept.
  3. Potential impact (e.g., DoS, validation bypass, or supply-chain exposure).

We aim to acknowledge security reports within **72 hours** and ship a tested fix promptly.
