# @conxian/cli

The single entry command for self-hosting a Conxian stack: generate deployment
artifacts, bind your inputs, and run fail-closed diagnostics.

```bash
npm install -g @conxian/cli

conxian init                  # write conxian.json (mode 0600)
conxian validate              # check the config, no network calls
conxian generate --target docker-compose \
  --gateway-image ghcr.io/conxian/conxian-gateway:0.1.5 \
  --nexus-image   ghcr.io/conxian/conxian-nexus:0.4.23
conxian preflight             # connectivity check, fails closed
conxian doctor                # diagnose failures and print remediation steps
```

## What you provide

The database URI, the Bitcoin and Stacks RPC endpoints, the M2M token, the gateway
admin key and JWT secret, and an optional enclave KMS key. See
`docs/architecture/UNIFIED_CLI_AND_CLIENT_SUPPORT_BOUNDARY_2026.md` for the full
support boundary.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 1 | A check failed |
| 2 | Usage or input error |

## Notes

- **Images must be pinned.** `generate` refuses an untagged or `:latest` reference.
- **Secrets are never inlined.** Renderers emit `${VAR}` references; only `conxian env`
  writes real values, at mode 0600.
- **`doctor` does not change anything.** Every remediation is reported as
  `automated: false`. It tells you what to check.
- **The Gateway and Nexus images are not published yet** (#1555). `generate` will pin
  whatever tag you name; it cannot make that tag real.

## Commands

| Command | Purpose |
| --- | --- |
| `init` | Write a validated client configuration |
| `validate` | Validate without touching the network |
| `env` | Print or write the environment file the targets reference |
| `generate` | Render docker-compose, NixOS, Helm, or systemd artifacts |
| `preflight` | Run the 8-point connectivity diagnostics once |
| `doctor` | Classify failures and print remediation; `--watch` to poll |
