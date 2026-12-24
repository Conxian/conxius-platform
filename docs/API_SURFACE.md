# API surface — conxius-platform

Measured 2026-12-24 from `services/admin-dashboard/src/app/api/**/route.ts`.
39 route files, 44 handlers: 1 DELETE, 29 GET, 13 POST, 1 PUT.

This is an inventory of what exists, not an OpenAPI contract. No `openapi.json` is published yet.

| Methods | Path | File |
|:---|:---|:---|
| GET | `/api/cart/mandates/:id/checkout` | `cart/mandates/[id]/checkout/route.ts` |
| GET | `/api/cart/mandates/:id` | `cart/mandates/[id]/route.ts` |
| GET | `/api/deployment/blueprint` | `deployment/blueprint/route.ts` |
| GET | `/api/erp` | `erp/route.ts` |
| GET | `/api/governance/votes/:proposalId` | `governance/votes/[proposalId]/route.ts` |
| POST | `/api/governance/votes` | `governance/votes/route.ts` |
| GET | `/api/health` | `health/route.ts` |
| GET | `/api/metrics` | `metrics/route.ts` |
| GET | `/api/multidimensional/metrics` | `multidimensional/metrics/route.ts` |
| POST | `/api/secrets` | `secrets/route.ts` |
| GET | `/api/status` | `status/route.ts` |
| POST | `/api/support/sync` | `support/sync/route.ts` |
| GET, POST | `/api/v1/ctusd/vaults` | `v1/ctusd/vaults/route.ts` |
| GET | `/api/v1/frontends` | `v1/frontends/route.ts` |
| GET | `/api/v1/governance/claims/activation-status` | `v1/governance/claims/activation-status/route.ts` |
| POST | `/api/v1/governance/claims/convert` | `v1/governance/claims/convert/route.ts` |
| GET, POST | `/api/v1/governance/claims` | `v1/governance/claims/route.ts` |
| POST | `/api/v1/governance/claims/transition` | `v1/governance/claims/transition/route.ts` |
| GET | `/api/v1/governance/funded-roles/history` | `v1/governance/funded-roles/history/route.ts` |
| GET | `/api/v1/governance/funded-roles` | `v1/governance/funded-roles/route.ts` |
| GET | `/api/v1/governance/operator-approval-templates` | `v1/governance/operator-approval-templates/route.ts` |
| GET | `/api/v1/governance/proposal-templates` | `v1/governance/proposal-templates/route.ts` |
| GET | `/api/v1/governance-console` | `v1/governance-console/route.ts` |
| GET | `/api/v1/launch/community` | `v1/launch/community/route.ts` |
| GET | `/api/v1/launch/contributor` | `v1/launch/contributor/route.ts` |
| GET | `/api/v1/liquidity/unified` | `v1/liquidity/unified/route.ts` |
| POST | `/api/v1/m2m/service-keys/:serviceId/rollback` | `v1/m2m/service-keys/[serviceId]/rollback/route.ts` |
| POST | `/api/v1/m2m/service-keys/:serviceId/rotate` | `v1/m2m/service-keys/[serviceId]/rotate/route.ts` |
| GET | `/api/v1/m2m/service-keys` | `v1/m2m/service-keys/route.ts` |
| DELETE, GET, POST, PUT | `/api/v1/m2m/tokens` | `v1/m2m/tokens/route.ts` |
| GET | `/api/v1/nostr/pl` | `v1/nostr/pl/route.ts` |
| GET | `/api/v1/operators` | `v1/operators/route.ts` |
| GET | `/api/v1/rewards/sources` | `v1/rewards/sources/route.ts` |
| POST | `/api/v1/settlement-engine` | `v1/settlement-engine/route.ts` |
| GET | `/api/v1/steward/dashboard` | `v1/steward/dashboard/route.ts` |
| POST | `/api/v1/telemetry` | `v1/telemetry/route.ts` |
| GET | `/api/v1/ui/telemetry/delivery` | `v1/ui/telemetry/delivery/route.ts` |
| GET | `/api/v1/ui/telemetry` | `v1/ui/telemetry/route.ts` |
| POST | `/api/v1/wallet/psbt` | `v1/wallet/psbt/route.ts` |

## Auth

M2M service keys are exercised under `/api/v1/m2m/*`; route auth behaviour is covered by
`src/tests/routeAuth.test.ts`. Treat every route as authenticated unless a test says otherwise.
