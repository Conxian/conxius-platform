# FDC3 3.0 Interoperability Path

This document describes how Conxian uses FDC3 3.0 and what the standard can
enhance. It is an implementation map, not a conformity claim. Official
definitions remain authoritative:

- [FDC3 Standard](https://fdc3.finos.org/docs/next/fdc3-intro)
- [`fdc3.payment`](https://fdc3.finos.org/docs/next/context/ref/Payment)
- [`StartPayment`](https://fdc3.finos.org/docs/next/intents/ref/StartPayment)
- [`fdc3.transactionResult`](https://fdc3.finos.org/docs/next/context/ref/TransactionResult)
- [App Directory](https://fdc3.finos.org/docs/next/app-directory/overview)

## 1. What FDC3 provides

FDC3 is a vendor-neutral interoperability standard for financial desktops. It
defines four things Conxian can use:

1. **Context data**: typed payloads such as `fdc3.instrument`,
   `fdc3.instrumentList`, `fdc3.contact`, `fdc3.organization`, `fdc3.order`,
   `fdc3.trade`, `fdc3.payment`, and `fdc3.transactionResult`.
2. **Intents**: named actions that route a context to a capable application,
   such as `ViewInstrument`, `ViewQuote`, `ViewChart`, `ViewOrders`,
   `ViewHoldings`, `ViewAnalysis`, `ViewContact`, `ViewProfile`, and
   `StartPayment`.
3. **App Directory (AppD)**: a machine-readable record that lets a Desktop Agent
   discover an application, its launch URL, its intents, and the contexts it
   listens for or raises.
4. **Desktop Agent APIs**: context sharing, intent resolution, user channels,
   app channels, and agent bridging. The Desktop Agent is supplied by the host
   (OpenFin, Finsemble, Glue42, etc.), not by Conxian.

## 2. What FDC3 can enhance at Conxian

| Conxian surface | FDC3 enhancement | Current status |
|---|---|---|
| Asset and market views | Publish `fdc3.instrument` / `fdc3.instrumentList`; resolve `ViewInstrument`, `ViewQuote`, `ViewChart`, `ViewAnalysis` | Core context types and platform resolver implemented; connector listens for the view intents |
| Treasury and order workflows | Resolve `ViewOrders`, `ViewHoldings`; broadcast `fdc3.order` / `fdc3.position` where applicable | AppD declares the intents; connector listens and logs context but does not broadcast |
| Payment initiation | Resolve `StartPayment` with `fdc3.payment`; return `fdc3.transactionResult` | Context, AppD, Gateway `pacs.008` translation route, and connector proxy implemented and tested against a mock Gateway; signed settlement remains separate |
| Counterparty and identity views | Resolve `ViewContact` and `ViewProfile` with `fdc3.contact` / `fdc3.organization` | Resolver implemented; connector listens for both intents and AppD declares them |
| App discovery | Serve `/v2/apps` and `/v2/apps/{appId}` with a `conxian.connector` AppD record | Implemented in the platform and mirrored by the connector Worker |
| Desktop launch | Stable launch URL `https://app.conxian-labs.com/fdc3` | Deployed and verified |
| Hardware-backed signing | Carry `fdc3.payment` into the SDK's versioned signed-intent hash | Implemented in `conxius-enclave-sdk`; execution and finality remain gated |
| Cross-application workflows | Agent bridging and user/app channels | Connector listens on the current user channel and the `conxian.quotes` app channel for `fdc3.instrument`; no bridging deployment is claimed |

## 3. Standards boundary

- `fdc3.payment` maps to ISO 20022 `pacs.008` (`FIToFICustomerCreditTransfer`).
  It requires `amount`, `currency`, `debtor.account`, and `creditor.account`;
  `id`, `name`, `agent`, and `networkRouting` are optional.
- `StartPayment` returns `fdc3.transactionResult` with `status` one of
  `Created`, `Deleted`, `Updated`, or `Failed`.
- `fdc3.instrument` identity is `id`-or-ticker; a Conxian asset id may be
  present as an additional identifier but is not required by FDC3.
- The old `conxian.settlement` context is a legacy extension. It is retained only
  for reconstructing pre-migration signed intents with canonical hash version 1.

## 4. Repository map

| Repository | FDC3 responsibility | Current change |
|---|---|---|
| `lib-conxian-core` | Context types, validation, fail-closed intent parsing | PR #624 |
| `conxian-gateway` | ISO 20022 `pacs.008` to `fdc3.payment` translation and `POST /api/v1/ingress/fdc3/payment` | PR #1007 |
| `conxius-platform` | Resolver, AppD record, `/v2/apps` endpoints | PR #1643 |
| `conxius-platform` | Connector launch surface at `app.conxian-labs.com/fdc3` | PR #1644 |
| `conxius-wallet` | Standard FDC3 bridge instead of private Android intent filters | PR #1050 |
| `conxius-enclave-sdk` | `fdc3.payment` signed-intent context and versioned hash | PR #810 |
| `conxian-business` | Cross-repo tracking and workflow enablement | Issue #2177, PR #2176 |

Historical FDC3 issues in `conxius-platform`, `conxius-wallet`, and
`conxius-enclave-sdk` are closed research or prior implementation cycles. The
open work is tracked in [Conxian/conxian-business#2177](https://github.com/Conxian/conxian-business/issues/2177).

## 5. Open gaps

- A real third-party Desktop Agent must discover `conxian.connector`, resolve
  `StartPayment`, and complete an end-to-end journey. The current verification
  covers the AppD endpoints, the connector proxy with a local mock Gateway, and
  the Gateway translation tests, not a vendor host.
- The connector must be configured with `CONXIAN_GATEWAY_FDC3_PAYMENT_URL` and
  `CONXIAN_GATEWAY_FDC3_PAYMENT_TOKEN`. Without them it returns `501` with a
  `Failed` transaction result. The Gateway route translates only; signed,
  attested settlement remains `POST /api/v1/ingress/iso20022`.
- FDC3 3.0 Security and Identity (`GetUser`) is intentionally not advertised.
  It is experimental and requires an app signing key, published JWKS, signed
  `fdc3.security.userRequest`, and audience-scoped wrapped JWT. That is a
  separate identity-boundary project, not a `StartPayment` dependency.
- No FDC3 conformity, certification, settlement finality, or custody claim is
  made.

---
*Maintained by Conxian engineering. This document is implementation guidance,
not normative FDC3 text.*
