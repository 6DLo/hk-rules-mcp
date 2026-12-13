# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `0.1.x` (`main`) | Yes |

## Security & Privacy Architecture

`hk-rules-mcp` is designed as stateless, zero-PII public statutory infrastructure:

- **Zero Payload & Zero IP Retention**: Demand telemetry (`TelemetryStore`) records aggregate tool invocation counts and statutory trap-warning flags only. Property values, salaries, dates, account balances, and raw client IP addresses are never logged or persisted (rate-limit buckets hash client IPs with an ephemeral in-memory random salt).
- **Strict Runtime Bounds**: HTTP endpoints enforce a `64 KB` request body ceiling (`413`), bounded JSON-RPC batches (`1..20`), per-IP sliding-window rate limiting (`429`), strict integer/boolean/enum/ISO-date validators (rejecting float truncation and `bool`-as-`int` confusion), and bounded array sizes.
- **Hardened Container & Supply Chain**: Production containers run as non-root UID `10001` with hash-pinned dependencies (`requirements.lock`), FastAPI interactive docs disabled (`404`), zero `subprocess` imports in `server/`, and `40`-character commit-SHA pinning across all GitHub Actions workflows.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Instead, report vulnerabilities privately via **[GitHub Private Vulnerability Reporting](https://github.com/DUCKJAIII/hk-rules-mcp/security/advisories/new)** on this repository, including:
1. Affected endpoint, MCP tool, or workflow file.
2. Minimal reproduction payload or proof of concept.
3. Potential impact (e.g., DoS, validation bypass, supply-chain exposure).

We aim to acknowledge reports within 72 hours and ship a tested fix promptly.
