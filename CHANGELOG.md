# Changelog

## v0.7.0

- Schema 20 adds default-off per-attempt host-assisted dispatch scopes, durable receipts/events, and `dispatch configure/prepare/begin/record/status` commands.
- Documented verified local App-to-CLI dispatch through Codex's input queue, including optional `queue --resume` when the recipient can reuse its execution token. Each session can choose bounded polling or wait for a reliable host message.
- Atomically consume prepared state before a host call; uncertain results/crashes never trigger automatic resend. Preserve late host facts and report state without approving evidence.
- Link accepted receipts to legacy notifications transactionally; fence ordinary notify record/retry against dispatch-owned attempts and new prepare after legacy success.
- Reconcile unresolved receipts before execution release/endpoint or boundary changes, upgrade preflight, and migration/apply. Migration preserves data and refuses incompatible table collisions without replacement.

- Schema 19 adds CR-ID-scoped body grants for revision handoffs. These grants cover the linked CR body only.
- Added authorized, audited `handoff declare-writes` for pending legacy contracts; missing declarations block new claims, while explicit empty declarations remain read-only and existing claims can report.
- Fixed reviewer identity fallback on every reviewer-action call and added identity checks to author submit/resubmit. New review claims respect stop/deadline; late claimed decisions and release remain allowed.
- Prevented endpoint termination during active execution reservations. Upgrade preflight now rehearses migration in memory, reports reservations without tokens, and refuses readiness on conflicts; migration apply rejects active reservations.

- Schema 18 requires one responsible agent per project role and one role per agent. Migration preserves existing data and rejects conflicting legacy live or routing identities.
- Added `role boundary-set/list`, non-overlapping declared write prefixes, and repeatable `--write-path` on `register` and `cr create-handoff`; claim rechecks the declared boundary. Historical write grants remain empty.
- Added cooperative `agent execution-acquire/release/list` with one non-expiring slot per role, matching tokens on execution transitions, retained generations, and operator-confirmed release after drain. This does not start/stop CLI processes or sandbox filesystem writes.

- Added schema migration v17 with explicit `milestone` and `hybrid` execution modes while preserving schema-v16 milestones and controls.
- Added atomic hybrid milestone creation with `--mode hybrid --duration <duration>` so the milestone and finite global deadline start together.
- Enforced active global deadlines for hybrid `next`, `watch`, claim, notification, and closure paths; deadline-first leaves the milestone open until explicit extension or restart.
- Preserved milestone-only operation with renewable finite shift leases and time-only operation through the existing shift workflow.
- Added schema migration v16 with one open project milestone, required milestone-handoff links, milestone audit events, and `milestone.create`/`milestone.close` permissions seeded to `planning` and `sm`.
- Added `milestone create/list/show/status/close` and `register --milestone`, including read-only closure diagnosis and explicit blocker reporting.
- Required a finite active global or target-role shift before milestone-linked work appears through `next`, can be claimed, or accepts a successful peer-notification record, while preserving unlinked handoff behavior.
- Made authorized milestone closure require evidence and explicit `--end-shift all`, committing milestone completion and the global stop atomically without treating shift expiry as milestone completion.
- Exposed mechanical readiness as `READY_FOR_PLANNER_CLOSE` and documented the planner LLM decision boundary: close when registered planned activities are complete while keeping user validation and release approval separate.
- Added milestone audit and summary output to `baton-report` and synchronized worker, planner, bootstrap, upgrade, schema, and project setup guidance.

## v0.6.0

- Added schema migration v15 with ordered many-to-one completion outcome CR links while preserving `handoff_jobs.outcome_cr_id` as the first-link compatibility projection.
- Made `finish --outcome-cr` repeatable and added reviewer-authorized `handoff outcome-cr-link` for append-only blocker links discovered after completion.
- Derived blocking resolution from every linked outcome CR, so one implemented CR cannot hide another open or terminal-unimplemented blocker.
- Added permission-gated `notify observe` audit records with fixed result and reason-class allowlists, without changing notification delivery, recovery, claim, or handoff lifecycle state.

## v0.6.0rc9

- Made unlimited newest-first output the `notify list` default for recent operational audits, with explicit `--order oldest` available for chronological history.
- Added positive result limits, exclusive notification-ID cursors, and recovery-only filtering to `notify list`.
- Applied the same composable notification audit filters to text and JSON output without changing schema v14 or stored notification history.

## v0.6.0rc8

- Added schema migration v14 with monotonic notification delivery attempts and explicit same-recipient recovery linkage while preserving existing notification and workflow rows.
- Added `notify candidates` for ready handoffs without predecessor edges and enforced project-local shift controls when successful delivery results are recorded.
- Added one controlled `notify retry` recovery record for stale, open, unclaimed work, with active-session, capacity, shift, and duplicate-recovery checks.
- Preserved the compatible notification-state projection while adding factual no-record context, latest delivery information, and recovery counts.
- Added a version-matched `baton guide show upgrade` document with current release changes, safe per-project migration steps, and consuming-project `AGENTS.md` review requirements.

## v0.6.0rc7

- Added derived blocking-result contexts to `status`, `handoff show`, and `baton-report summary`, separating historical totals by open, implemented, terminal-unimplemented, and missing outcome-CR relationships without rewriting completion evidence.
- Kept the RC6 `outcome.blocking` and report `blocking_outcomes` totals as compatibility aliases while making their cumulative audit meaning explicit.
- Replaced broad exact-source CR candidates with mechanically eligible adoption candidates only for approved CRs without an official implementation link, and added opt-in neutral related-handoff inspection.
- Split active and historical CR review claimant projections while preserving the legacy database field and JSON compatibility value.
- Kept schema v13 unchanged; RC6 projects require only `baton migrate --check` and no data backfill.

## v0.6.0rc6

- Added reviewer-authorized `cr link-handoff` recovery for adopting an existing finished handoff with an exact `cr:<CR-ID>` source reference, verified effective commit evidence, and a non-blocking completion result.
- Added official CR link and unlinked exact-source candidate diagnostics to `cr status` and `cr show`, while keeping adoption explicit, audited, and idempotent instead of backfilling links automatically.
- Prevented `cr mark-implemented` from accepting a linked implementation or replacement chain whose finished result is marked blocking.
- Kept schema v13 unchanged; RC5 projects require a compatibility check but no schema migration for RC6.

## v0.6.0rc5

- Added schema migration v13 with structured handoff completion outcomes, blocking-result flags, optional outcome CR links, and append-only completion-evidence corrections.
- Validated explicit completion commit references as local Git commits, stored canonical commit IDs, rejected missing or non-commit objects by default, and added an audited unresolved-reference override.
- Added completion outcome filters and status/report summaries without changing the existing lifecycle states or after-completion dependency behavior.
- Added explicit project schema compatibility and workflow-readiness fields to `project info` and `upgrade preflight`, including read-only diagnosis of recognized older schemas.
- Added a mandatory pre-release documentation and guide alignment gate.

## v0.6.0rc4

- Added read-only `upgrade preflight` checks that work against known older schemas and report maintenance-stop, waiter, active handoff, and claimed CR-review blockers by ID before executable replacement.
- Added `notify status` with derived `host_accepted_unclaimed`, stale, and claimant states while preserving the schema-v12 `sent` storage value for compatibility.
- Added `next --explain`, timeout diagnostics for `wait` and `watch`, and advisory active-session role mismatch warnings without restricting explicit multi-role operation.
- Added filtered `cr list` output for planner review-queue discovery and documented push-first addressable-idle operation for reachable Codex planner tasks.
- Kept schema v12 unchanged and improved migration blocker errors with concrete object IDs and recovery guidance.

## v0.6.0rc3

- Added an installed bootstrap-guide notice for per-project schema v11-to-v12 migration, safety prerequisites, backup behavior, and RC3 compatibility boundaries.
- Kept schema v12 unchanged from RC2; projects already migrated with RC2 require only a schema check.

## v0.6.0rc2

- Added schema migration v12 with per-retry handoff attempts, attempt-scoped notification deduplication, and audited replacement relationships for cancelled CR implementation handoffs.
- Allowed a CR to reach `implemented` when every cancelled implementation has an explicit replacement chain ending in a finished handoff.
- Rejected duplicate handoff dependencies before database writes, opened newly registered work immediately when all predecessors were already finished, and warned when registration targets a failed predecessor.
- Removed trailing whitespace from empty Baton-managed CR frontmatter values.
- Clarified separate `baton-report` discovery, shared worktree database errors, retry notification behavior, and remediation dependency policy.

## v0.6.0rc1

- Added schema migration v11 with optional workstream routing for handoffs and CR reviews, concrete CR review claims, audited review release, and one-active-unit capacity per agent identity.
- Added integration fan-in guidance: parallelize independent evidence workstreams while serializing the final merge, acceptance, and Gate release decision.
- Added schema migration v10 with opt-in Codex peer session/model metadata, direct-successor notification planning, audited delivery results, duplicate-success suppression, and polling fallback guidance.
- Added audited `cancel-withdraw` recovery from `cancel_requested` to the existing claim while preventing retired CR implementation work from being resumed.
- Added schema migration v9 with cooperative `cancel_requested` handoff cancellation, claimant `cancel-ack`, audited emergency force cancellation, CR supersession, and linked implementation retirement.
- Blocked in-place schema migration while waiters, in-progress handoffs, or cancellation acknowledgements remain active.
- Added combined `watch` polling for planner/SM roles, prioritizing assigned CR reviews before ready handoffs while retaining bounded shift and automatic interval behavior.
- Defined planner reconciliation handoffs and state-specific policy for incompatible approved design changes without rewriting immutable CR bodies.
- Added schema migration v8 with submitted and approved CR body hashes, approval-time verification, explicit legacy `cr seal`, and implementation claim/finish integrity guards.
- Moved new mutable CR bodies to branch-independent `.baton/change-requests/`, added stable `cr:CR-ID` handoff references and `cr show`, and retained all existing CR paths without relocation.
- Added `BATON_DB` and `BATON_WORKSPACE_ROOT` support for one local control database shared safely by isolated Git worktrees, plus generated `.baton/.gitignore` protection.
- Documented that Baton completion does not integrate commits across branches and that planners must gate downstream work until required commits are present.
- Added schema migration v7, explicit failed handoffs, automatically submitted failure CRs, reviewed retry/cancel resolution, and blocked dependency preservation.
- Added `handoff.register` authority with restricted defaults for new projects and compatibility grants that preserve existing registration behavior during upgrades.
- Added optional shared `baton.toml` Git workspace integration with backward-compatible `off`, default-on-enable `warn`, and enforced `strict` policies.
- Added schema migration v6, `workspace check/events`, handoff register/claim/finish commit provenance, ancestry checks, read-only report integration, and audited `workspace.override` authority.
- Required Baton agents and planners to delegate exclusively through registered handoffs instead of creating subagents, child tasks, parallel agent sessions, or delegated background agents, while documenting that host policy remains the enforcement layer.
- Required workers to inspect shift controls before their first wait, create the default `4h` role shift only when no applicable control exists, preserve active deadlines, and require user or SM authority to restart expired or stopped role/global scopes.
- Added read-only `handoff show` and `handoff list` commands so workers can inspect complete work contracts before claiming.
- Added `.baton/project.json` as the Git-independent project boundary for databases, CR documents, agent identity, and nested command execution.
- Anchored `baton-report` to the same nearest Baton marker as the main CLI.
- Added schema migration v5 and `baton project info` for diagnostic creation and migration package versions while retaining schema history as the compatibility authority.
- Added safe in-place marker adoption, move/copy behavior, and rejection of ambiguous relative CR paths with external databases.
- Added bounded WAL-mode retry and transaction-time schema detection for concurrent project initialization.
- Hardened checked layout migration with in-progress-work and global-stop checks, validated backups, and a legacy-path redirect to the canonical database.
- Made schema migrations explicit and backed up; normal workflow commands now reject pending migrations instead of applying them implicitly.
- Restricted CR revision handoffs to the author role, included reviewer feedback in their objective, and made Markdown synchronization atomic with concurrent-edit detection and explicit `cr sync` recovery.
- Added microsecond UTC event timestamps and deterministic audit ordering for events with identical legacy timestamps.
- Added multi-project isolation, project-root resolution, handoff inspection, migration race, CR edit-conflict, and audit-order regression coverage.
- Added Python packaging with `baton` and `baton-report` console entry points for isolated pipx installation.
- Added a temporary-home pipx lifecycle test that verifies install, executable update, command and environment removal, and project database preservation.
- Added checked project database discovery and migration from legacy tool layouts, with explicit source paths, in-memory rehearsal, plan tokens, active-waiter protection, validated backups, and no implicit database merging.
- Bundled version-matched bootstrap, worker, and planner instructions behind `baton guide` for agents using a pipx installation without a Baton source checkout.
- Added `baton help [COMMAND ...]` as a conventional equivalent to nested `-h`/`--help`, distinct from the longer agent operating guides.

## v0.5.1

- Added reproducible v0.5.0 idle-wait CPU, memory, SQLite growth, lease cleanup, thermal interpretation, and distribution evidence.
- Added a planner policy for dependency-safe parallel handoffs and strengthened worker prompts to suppress ordinary timeout and unchanged-wait reports.

## v0.5.0

- Made automatic polling the default for handoff and CR review waits, targeting three seconds per active waiter with a 30-second cap and stable jitter.
- Added schema migration v4 for short-lived waiter heartbeat leases, including stale lease cleanup and fixed-interval compatibility.
- Bounded polling sleep by the remaining timeout so a scaled interval cannot overrun a short wait deadline.
- Added concurrent waiter, automatic scaling, stale cleanup, fixed override, timeout, migration, and data-preservation coverage.
- Made English the canonical documentation language and added Korean overview and schema navigation.

## v0.4.1

- Added a dedicated named Gate operations guide covering ownership, emergency transfer, cancellation scope, terminal states, audit, upgrades, and execution-conflict limitations.

## v0.4.0

- Added named workflow gates for handoffs that must wait for a future or manually resolved stage.
- Added default creator ownership, optional joint owners, owner release/cancel, and audited emergency ownership transfer through `gate.manage`.
- Added transactional gate release promotion and gate cancellation propagation while preserving unrelated queue branches.
- Added schema migration v3 and read-only gate audit/summary reporting.
- Documented the staged Sol/Tera review workflow and durable Markdown artifact pattern from GitHub issue #3.
- Added gate ownership, migration, promotion, cancellation, reporting, and independent-queue regression coverage.

## v0.3.0

- Added scoped handoff cancellation through `baton cancel` and the `handoff.cancel` role permission.
- Added schema migration v2 to grant `handoff.cancel` to the default `sm` role without changing existing workflow data.
- Added `role permission-remove` and preserved project-specific permission revocations across later migrations.
- Made no-op wait polling silent while preserving ready, transition, timeout, and stop output.
- Added `baton --version`, `baton migrate --check`, and expanded command help.
- Clarified the required agent wait loop, cancellation scope, and install versus upgrade procedures.
- Added regression coverage for cancellation authorization, dependency propagation, unrelated queue preservation, quiet waits, and v0.2.0 database migration.

## v0.2.0

- Added versioned, transactional database migrations through `baton migrate`.
- Preserved `baton update` as a deprecated migration alias for v0.1.6 compatibility.
- Added data-preservation, idempotency, newer-schema rejection, and rollback regression coverage.
- Cancelled blocked handoffs recursively when a required upstream handoff is cancelled.
- Added dependency wait, promotion, and cancellation cascade regression coverage.
- Clarified the required bounded-wait loop for role agents.

## v0.1.6

- Added `baton update` as an explicit idempotent database upgrade command.
- Documented the post-upgrade `baton update` flow for consuming projects.
- Added an update regression test for newly seeded default permissions.

## v0.1.5

- Prevented self-review CRs where `author_role` and `reviewer_role` are the same.
- Added `cr.admin` permission for administrative CR remediation.
- Added `cr reassign-reviewer` and `cr cancel` with audit events and Markdown frontmatter sync.
- Documented the self-review prevention and remediation flow.

## v0.1.4

- Added the read-only `baton-report` CLI for audit and summary output.
- Added an SM agent reading path and setup checklist to the README.

## v0.1.3

- Changed default wait polling interval from 30 seconds to 3 seconds for faster handoff and CR review response.
- Added validation that `--interval` must be at least 1 second.
- Updated wait interval documentation and agent prompts.
- Removed remaining prototype wording from user-facing Baton documentation and CLI help.

## v0.1.2

- Documented how to use Baton from another project.
- Added copyable Codex agent prompts for handoff workers, CR reviewers, and revision workers.
- Clarified stable distribution through release tags, submodules, plain clones, and release archives.
- Documented default wait settings: `--timeout 900` and `--interval 30`.
- Updated the README introduction from prototype wording to Baton CLI wording.

## v0.1.1

- Aligned CR reviewer permission behavior with the documented workflow.

## v0.1.0

- Added the SQLite-backed Baton CLI for handoff, CR review, shift control, stop/resume, and agent identity workflows.
