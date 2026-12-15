# Security

## Threat model

| Environment | Intended use |
|-------------|----------------|
| Local workstation | Trusted operator, loopback binding |
| Trusted LAN | Behind existing authenticated reverse proxy |
| Public Internet | **Unsupported** — no authentication or tenant isolation |

## Runtime isolation

Production Compose defaults: non-root UID/GID 10001, read-only root, `cap_drop: [ALL]`, `no-new-privileges`, bounded tmpfs, memory and CPU limits.

## API protection

- Server-side `APIConstraints` (reject, no silent clamping of scientific parameters)
- Aggregate work-unit budget
- Bounded concurrent and queued experiment admission
- Subprocess-isolated runs with wall-clock deadline (`kill` on expiry)
- Request body size limit
- Export response size enforcement with deterministic trimming

**Cancellation limitation:** deadline expiry terminates the worker subprocess; in-flight work is not continued after the slot is released.

## Headers

Production responses include CSP, `X-Content-Type-Options`, `Referrer-Policy`, and restrictive `Permissions-Policy`. OpenAPI UI is disabled when `ANTHROPOS_ENV=production`.

## Supply chain

CI runs dependency and container vulnerability scans and generates an SBOM artifact. Unresolved critical/high runtime findings require documented exception before merge.