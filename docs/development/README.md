# Development Documentation

This directory contains version-controlled design material for Baton changes that are not yet
part of the released product contract.

## Boundary

- `docs/development/plans/` contains proposed implementation plans and unresolved policy decisions.
- Future architecture decisions should use `docs/development/decisions/`.
- Development documents are committed and pushed to the remote repository for review and history.
- They are not bundled in the installed `agents_baton` package and are not available through
  `baton guide show`.
- GitHub source archives include them because they are tracked source files.

Released behavior belongs in `README.md`, CLI help, the canonical operating documents under
`docs/`, and the version-matched guides under `src/agents_baton/guides/`. Those documents must not
describe a proposed command or schema as available before implementation.

Project-local databases, credentials, temporary investigation output, and uncommitted operational
feedback belong under `.baton/` or another ignored local path, not in this directory.

## Document Index

Read development documents in this order when changing execution policy:

| Order | Document | Status | Purpose |
| --- | --- | --- | --- |
| 1 | [`decisions/execution-boundary-modes.ko.md`](decisions/execution-boundary-modes.ko.md) | Accepted | Policy authority for time-only, milestone-only, hybrid, late reports, and deadline-first behavior; also lists deferred decisions. |
| 2 | [`plans/milestone-and-shift-execution-policy.ko.md`](plans/milestone-and-shift-execution-policy.ko.md) | Implemented | Schema 16 milestone and finite-shift foundation. |
| 3 | [`plans/execution-boundary-modes-v17.ko.md`](plans/execution-boundary-modes-v17.ko.md) | Implemented | Schema 17 implementation stages, migration, tests, and documentation-gap result. |

The decision record is the policy authority. Plans describe how one version implements that policy.
Released README, CLI help, schema documentation, and bundled guides remain the authority for an
installed version.

## Plan Status

Every plan must identify its status near the top using one of these values:

```text
Draft -> Accepted -> Implementing -> Implemented
                          \-> Superseded
```

- `Draft`: under discussion; implementation must not begin from unresolved requirements.
- `Accepted`: policy and scope are approved for implementation.
- `Implementing`: code, migration, tests, and release documentation are in progress.
- `Implemented`: the plan records the released version and commit or pull request.
- `Superseded`: replaced or abandoned, with a link to the replacement or decision.

Before a release, promote implemented behavior into the release documentation, update the plan
status and implementation references, and run the mandatory documentation-gap review from
`docs/release-process.md`.

## Multi-device Execution Review (2026-10-05)

- [`decisions/multi-device-execution-review.ko.md`](decisions/multi-device-execution-review.ko.md): superseded preservation review; original evidence is retained. The subsequent user-approved single-agent policy is authoritative.
- [`plans/minimal-multi-device-executor.ko.md`](plans/minimal-multi-device-executor.ko.md): draft local-authority and per-device executor design, optional relay, evidence verification, fencing, and recovery. The single-agent responsibility policy is now approved and locally implemented; executor/gateway details remain draft.

Read these after the execution-boundary decision and schema 16/17 plans. Existing source changes and unresolved host adapter/scheduler decisions are preserved.

## Current Single-Agent Role Policy (2026-10-05)

1. [`decisions/single-agent-role-boundaries.ko.md`](decisions/single-agent-role-boundaries.ko.md): Accepted; user-approved replacement of the previous multiple-agent-per-role contract, explicit write declarations, and implementation limitations.
2. [`plans/single-agent-role-boundaries-v18.ko.md`](plans/single-agent-role-boundaries-v18.ko.md): Implemented locally, unreleased; schema 18 code and isolated verification scope. A published commit/tag reference remains required before release.
3. [`plans/minimal-multi-device-executor.ko.md`](plans/minimal-multi-device-executor.ko.md): remaining draft executor/authority/relay design; follow the above policy for identity and role boundaries.

The earlier statement that the multiple-agent product contract is preserved is superseded by this decision. Operational DB migration, credentials, real session control and publication are outside the implementation approval.

## Delegation Milestones (2026-10-07)

[`plans/delegation-milestones.ko.md`](plans/delegation-milestones.ko.md) is the next development
roadmap. Read it after the schema 17/18 decisions and implementation records. It records the
read-only review findings, outstanding decisions, ordered milestones, and completion evidence:

```text
BATON-DEV-M0 reviewed baseline
 -> BATON-DEV-M1 identity/shift/endpoint corrections
 -> BATON-DEV-M2 write contracts, migration preparation, and guide alignment
 -> BATON-DEV-M3 host capability and direct-user authorization contract
 -> BATON-DEV-M4 opt-in single-device dispatch and completion verification
 -> BATON-DEV-M5 later multi-device executor integration
```

These are planning identifiers, not milestones registered in an operational Baton database.
The `BATON-DEV-` prefix distinguishes this roadmap from other projects and CLI examples.
The roadmap distinguishes inherited test reports from directly verified results. Future adapter,
receipt, gateway, and scheduler details remain proposed until their decision records are accepted.

[`plans/manager-client-architecture.ko.md`](plans/manager-client-architecture.ko.md) is a draft
responsibility split for that roadmap. It proposes a host adapter without a mandatory new server
for the first Mac integration, and a later authority gateway for multi-device clients. Service
deployment and authorization contracts remain undecided; this is not released functionality.

[`decisions/delegation-safety-contracts.ko.md`](decisions/delegation-safety-contracts.ko.md)
records the accepted D1/D2 contracts, endpoint drain policy, upgrade rehearsal/reservation
checks and required reservations for a future automatic adapter. Local dev4/schema 19 work
implements the safety changes only; server/client parent-project management remains a draft.
Follow the roadmap's current results for directly executed isolated checks, not inherited reports.

## Reproducible Verification Examples

[`verification/two-client-example.ko.md`](verification/two-client-example.ko.md) records the
two-local-client example, commands, directly observed results, and remaining multi-device gaps.
Run `python3 examples/two-clients.py` from the source checkout. It uses two child processes and
one disposable authority DB; it is not a network gateway or a real two-device validation.

[`verification/dev4-checkpoint.ko.md`](verification/dev4-checkpoint.ko.md) summarizes the
local dev4 checkpoint scope, excluded operational material, and the 2026-10-13 isolated
37-suite regression result. It is not a release or a deployment record.

## Mac Host Capability Investigation (2026-10-13)

[`decisions/mac-host-authorization-boundary.ko.md`](decisions/mac-host-authorization-boundary.ko.md)
separates directly observed local App-tool results, tool-defined authorization rules, unverified
transport behavior, and user inputs required for an isolated trial. The legacy dynamic list route
was unavailable; the MCP inventory/self-read worked, while self-wait was explicitly rejected.
No message was sent. This is not public API documentation or a cross-thread delivery test.

[`plans/host-assisted-delegation-m4.ko.md`](plans/host-assisted-delegation-m4.ko.md) proposes a
mock-first, host-assisted adapter direction accepted by the user on 2026-10-13. A separate checkout
or worktree is not required: tests may use the current source checkout with disposable DB/output
paths and a read-only source scope. The subsequent product receipt decision defines opt-in and
durable bookkeeping; live approval provenance and App reservation-token lifecycle remain unverified. The standalone CLI is not
assumed to have direct access to App-internal tools.

[`decisions/host-assisted-mock-contracts.ko.md`](decisions/host-assisted-mock-contracts.ko.md)
records the accepted mock-only v1 contract. The development prototype stores opt-ins and durable
receipts in a disposable authority DB, with default-off scope, no automatic resend after uncertain
delivery, and no automatic completion or evidence approval.

[`verification/host-assisted-mock.ko.md`](verification/host-assisted-mock.ko.md) records the
implementation, 20 focused scenario checks, 16 related boundary checks, execution commands, and
limits. Run `PYTHONDONTWRITEBYTECODE=1 python3 examples/host_assisted_mock.py` or
`bash tests/host-assisted-mock.sh` from the current source checkout. This is a mock transport,
not an installed CLI feature, receipt migration, real App authorization, or multi-device proof.

## Product Receipt Integration (0.7.0.dev5)

[`decisions/product-dispatch-receipts.ko.md`](decisions/product-dispatch-receipts.ko.md) records the
accepted local CLI/DB contract. [`verification/product-dispatch-receipts.ko.md`](verification/product-dispatch-receipts.ko.md)
records implementation and final isolated 39-suite verification, including 16 product receipt scenarios.
Schema 20 adds durable scopes/receipts/events, single-use begin, legacy notification projection and receiver
capacity pinning. Read `baton guide show dispatch` for the operating contract. This is not a live App
transport test, release, operational migration, or installation replacement.

[`plans/mac-app-dispatch-trial.ko.md`](plans/mac-app-dispatch-trial.ko.md) is the initial live-trial
checklist: exact existing local sender/receiver IDs, a disposable shared authority DB, direct human
authorization in the sending chat, one read-only handoff, and explicit failure/verification limits.
Product integration is committed as `d650b19`; no live message, installation replacement, or release
is authorized by this checklist. Agents match exact targets and scope to valid human authorization;
they do not require a separate human pre-send review or manual delivery confirmation.

[`guides/mac-app-dispatch-validation.ko.md`](guides/mac-app-dispatch-validation.ko.md) describes
AI-owned sending, receipt recording, read/wait completion verification, a minimal wake-up prompt,
and stop/reconciliation rules. The 2026-10-14 user clarification removes the earlier manual-review
gate, not the host tool's authorization requirements. Ambiguous targets or scope still require clarification.

[`verification/codex-cli-local-preflight.ko.md`](verification/codex-cli-local-preflight.ko.md)
records the separate interactive-shell CLI check. The selected local npm package reports metadata
version 0.121.0 but cannot execute because its native binary is missing. This initial result is historical;
the following temporary-install check verifies command support, not live delivery.

[`verification/codex-cli-01621-isolated.ko.md`](verification/codex-cli-01621-isolated.ko.md)
records the approved temporary CLI 0.162.1 installation, five passing command/parser checks and
separate PTY help check. Existing global CLI/Baton entry files remained unchanged. No authenticated
session, message delivery or Baton integration was exercised; the GCP delivery report remains user-provided evidence.

[`verification/codex-cli-two-session-e2e.ko.md`](verification/codex-cli-two-session-e2e.ko.md)
records the subsequent approved two-session trial preparation: pinned dev5 source and a fresh schema-20 DB,
before authenticated CLI sessions were available. The later release-gate record covers the live trial.
[`guides/codex-cli-peer-verification-request.ko.md`](guides/codex-cli-peer-verification-request.ko.md)
is a bounded request template for an already-authenticated external agent. Such a report is external
execution evidence, not a direct reproduction in the current Mac temporary environment.

[`verification/usd-cloud-host-messaging-report.ko.md`](verification/usd-cloud-host-messaging-report.ko.md)
reviews the 2026-11-18 user-supplied Baton 0.6.0 report: the actual sender used a host MCP tool,
not a shell queue command. It keeps earlier queue guidance and direct CLI help checks separate,
documents optional message references in v0.6.0, and distinguishes supplemental conversation from a new job notification.
Continuous Baton wait/watch is not required merely to verify this messaging flow; finite shift/stop rules still apply.

[`verification/0.7.0-release-gate.ko.md`](verification/0.7.0-release-gate.ko.md) records the
direct schema 15-to-20 migration, rollback on role collisions, isolated pipx upgrade from 0.6.0,
and release regression checks. It also records an App-to-CLI receipt, claim, and finish via the
local CLI queue, automatic resume using the retained execution token, and final 0.7.0 build checks.
