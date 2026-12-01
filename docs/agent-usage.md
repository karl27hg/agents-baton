# Agent Usage: Baton

English (primary) | [한국어 안내](../README.ko.md)

This document is for agents using or testing Baton.

Do not use a test Baton database to operate a live repository handoff queue unless the user explicitly asks for an experiment.

## Agent Rules

- Use `bin/baton`, not raw SQL, for normal operations.
- Use `--db` with a temporary database when testing.
- Use `docs/agent-prompt.md` when running as a wait worker.
- Use a stable profile name as the primary agent identity.
- Claim only jobs targeted to your role.
- Finish only jobs that you have claimed for your role.
- Record concrete evidence when finishing.
- Do not treat Baton DB state as active project workflow state.

## Minimal Agent Flow

```bash
bin/baton --db /tmp/baton.sqlite3 init
bin/baton --db /tmp/baton.sqlite3 shift status --role frontend
bin/baton --db /tmp/baton.sqlite3 shift start --role frontend
bin/baton --db /tmp/baton.sqlite3 wait --role frontend --timeout 900
bin/baton --db /tmp/baton.sqlite3 next --role frontend --explain
bin/baton --db /tmp/baton.sqlite3 claim HO-YYYY-MM-DD-001 --role frontend
bin/baton --db /tmp/baton.sqlite3 finish HO-YYYY-MM-DD-001 --role frontend --evidence "Evidence summary" --outcome pass
bin/baton --db /tmp/baton.sqlite3 shift status --role frontend
bin/baton --db /tmp/baton.sqlite3 wait --role frontend --timeout 900
```

This example uses Baton polling. The final `wait` starts the next polling cycle. Each session can also [wait for a host message](#wait-usage) when its work has a reliable notification path.
`--explain` reports why ready work is or is not eligible for the supplied agent identity. A registered-session mismatch is diagnostic; a different responsible identity is rejected. One identity cannot be responsible for multiple project roles.

## Optional Git Workspace Checks

When the shared project `baton.toml` enables Git integration, inspect the current source context and handoff baseline with:

```bash
bin/baton workspace check
bin/baton workspace check --job HO-YYYY-MM-DD-001
bin/baton workspace events --job HO-YYYY-MM-DD-001
```

No config means `off`; `provider = "git"` defaults to `warn`. In `strict`, report a mismatch instead of bypassing it. Only a role with `workspace.override` may authorize an intentional transition, and the command must include a concrete `--workspace-reason`. See `docs/git-integration.md` for the full policy and checkout procedure.

With isolated worktrees, set `BATON_DB` to one common control database and
`BATON_WORKSPACE_ROOT` to the current checkout. Do not initialize a DB in each worktree.

## Creating Downstream Work

A role may register downstream work only when it has `handoff.register`, a valid source reference, and no unapproved product-scope expansion. New projects grant this permission to `sm` and `planning`. Schema v7 migration grants it to existing active roles to preserve their previous implicit access; review and revoke those compatibility grants when the project requires centralized planning.

The planning agent must follow `docs/planner-prompt.md` before registering parallel work. Jobs are parallel only when their inputs, write sets, contracts, shared state, and accepted completion order are independent. Unknown independence is a dependency, not permission to run concurrently.

When planning must resume after worker execution, register a planning-role reconciliation handoff with every required worker job in `--depends-on`. Use a Gate when the final predecessor set is not yet known. The follow-up belongs to the role queue and may be resumed by the same responsible planning identity in a new runtime session, so its stored contract must not rely on private conversation context. A planner/SM with direct design authority may register implementation work without creating a self-reviewed CR; use CR review for proposals from another role or changes requiring independent/user approval.

```bash
bin/baton --db /tmp/baton.sqlite3 register \
  --title "Backend follow-up" \
  --role backend \
  --source-ref "cr:CR-YYYY-MM-DD-example" \
  --objective "Apply the approved API contract." \
  --exit-criteria "Backend behavior matches the approved API contract."
```

Duplicate dependency IDs are rejected before registration. If every listed predecessor is already `finished`, the new handoff starts as `open`; no manual promotion is needed. A failed predecessor keeps the handoff blocked and produces a warning. For standalone remediation, cite the failed job in `--source-ref` instead of making it a scheduling dependency.

Use `--depends-on` for sequential work:

```bash
bin/baton --db /tmp/baton.sqlite3 register \
  --title "QA regression" \
  --role qa \
  --depends-on HO-YYYY-MM-DD-001 \
  --objective "Verify the completed implementation." \
  --exit-criteria "QA evidence is recorded."
```

## Role Configuration

Agents can test role configuration in Baton databases:

```bash
bin/baton --db /tmp/baton.sqlite3 role add content-design --display-name "Content Design"
bin/baton --db /tmp/baton.sqlite3 role alias-add cd content-design
bin/baton --db /tmp/baton.sqlite3 next --role cd
```

Workflow authority is configured with role permissions. `sm` is seeded with all CR permissions, `handoff.cancel`, `handoff.register`, `handoff.evidence_correct`, emergency `gate.manage`, and `workspace.override` authority. `planning` is seeded with the CR review, retry registration, cancellation, and evidence-correction permissions required for failure and blocking-result decisions.

```bash
bin/baton --db /tmp/baton.sqlite3 role permission-list sm
bin/baton --db /tmp/baton.sqlite3 role permission-add architecture cr.review
bin/baton --db /tmp/baton.sqlite3 role permission-add architecture cr.approve
bin/baton --db /tmp/baton.sqlite3 role permission-add architecture handoff.cancel
bin/baton --db /tmp/baton.sqlite3 role permission-add architecture handoff.register
bin/baton --db /tmp/baton.sqlite3 role permission-add architecture handoff.evidence_correct
bin/baton --db /tmp/baton.sqlite3 role permission-add architecture gate.manage
bin/baton --db /tmp/baton.sqlite3 role permission-add architecture workspace.override
bin/baton --db /tmp/baton.sqlite3 role permission-remove sm cr.approve
```

Use `permission-remove` rather than editing SQLite when project policy revokes a seeded permission. Baton preserves that revocation across later migrations unless a migration explicitly introduces that same permission as a new default.

Do not change active project roles based on Baton results without SM/user approval.

## Workstream Routing

Keep roles as permission boundaries. Use a workstream to label domains handled by the single responsible agent in a role:

```bash
bin/baton --db /tmp/baton.sqlite3 role add integration --display-name "Integration"
bin/baton --db /tmp/baton.sqlite3 agent workstream-add api-contract \
  --role integration \
  --agent-id integration-api

bin/baton --db /tmp/baton.sqlite3 register \
  --title "Verify API contract" \
  --role integration \
  --workstream api-contract \
  --objective "Verify the changed API contract." \
  --exit-criteria "Compatibility evidence is recorded."
```

Use `--agent-id`, `BATON_AGENT_ID`, or the local identity file with `next`, `wait`, `watch`, and CR review waiting so Baton can match specialized work. Role-only records remain compatible and do not require workstream registration.

One concrete agent identity may own one active handoff or claimed submitted CR review. At integration fan-in, parallelize independent evidence checks across distinct roles, then make one final integration handoff depend on all required checks. Keep the final merge, acceptance, shared-environment mutation, and Gate release under one owner.

## Completion Outcomes And Evidence

`finish` records lifecycle completion. A completed validation or analysis should also record `--outcome pass|fail|conditional|inconclusive`; add `--blocking` to a non-pass result that needs review before success-dependent work. `--outcome-cr` links an existing decision CR. Use lifecycle `fail` instead when the handoff itself could not meet its exit criteria.

The compatibility `outcome.blocking` and report `blocking` values are cumulative audit totals. Use the open, implemented, terminal-unimplemented, and no-CR context counts plus `handoff show` fields `blocking_context` and `outcome_cr_status` to interpret current workflow context. Do not infer that rejected, cancelled, or superseded outcome CRs resolved or accepted the recorded risk.

Handoff dependencies are after-completion edges, so a finished non-pass validation satisfies them. Put success-dependent work behind a named Gate and have the planner or reviewer inspect the outcome before releasing it.

An explicit `--commit` must resolve to a local commit and is stored canonically. The audited unresolved override requires both `--allow-unresolved-commit` and `--unresolved-reason`. Correct a wrong finished reference with `handoff evidence-correct`; the original claimant or a role with `handoff.evidence_correct` appends the correction without rewriting history.

## Handoff Failure And Retry

Failure is not completion. A worker that cannot satisfy the claimed handoff's exit criteria reports it with a reason and available evidence:

```bash
bin/baton --db /tmp/baton.sqlite3 fail HO-YYYY-MM-DD-001 \
  --role backend \
  --reason "The approved contract cannot represent the required state." \
  --evidence "Contract validation failed."
```

Baton changes the original job from `in_progress` to `failed`, creates a failure CR authored by the target role, submits it to `planning` by default, and leaves every dependent job `blocked`. A planning failure defaults to reviewer `sm`; an explicit reviewer needs `handoff.register`, `cr.review`, `cr.request_revision`, `cr.approve`, `cr.reject`, and `cr.mark_implemented`.

The reviewer chooses one of these paths:

```bash
# Retry the same logical job and preserve its dependency edges.
bin/baton --db /tmp/baton.sqlite3 cr approve CR-YYYY-MM-DD-001 \
  --role planning --evidence "Retry with the corrected contract."
bin/baton --db /tmp/baton.sqlite3 retry HO-YYYY-MM-DD-001 \
  --role planning --cr-id CR-YYYY-MM-DD-001 \
  --reason "Apply the reviewed correction."

# Abandon the failed branch.
bin/baton --db /tmp/baton.sqlite3 cr reject CR-YYYY-MM-DD-001 \
  --role planning --reason "Do not retry this approach."
bin/baton --db /tmp/baton.sqlite3 cancel HO-YYYY-MM-DD-001 \
  --role planning --reason "Failure review rejected retry."
```

`retry` increments the original job's attempt and returns it to `open`; the target role must claim it again. Finishing the retry is the only action that can release its blocked dependents. Notification success is unique per attempt, allowing one new audited wake-up for the corrected baseline. After a successful retry, the reviewer may use `cr mark-implemented` because Baton links the retried job as the failure CR implementation. Cancellation requires the failure CR to be rejected or administratively cancelled first. Administrative `cr cancel` also cancels the linked failed job and its blocked descendants.

## Handoff Cancellation

Only an administrative role with `handoff.cancel` may cancel a handoff:

```bash
bin/baton --db /tmp/baton.sqlite3 cancel HO-YYYY-MM-DD-001 \
  --role sm \
  --reason "Work is no longer required."
```

For `blocked`, `open`, and reviewed `failed` jobs, this immediately cancels the selected handoff and recursively cancels only blocked descendants. An `in_progress` handoff becomes `cancel_requested`. The original claimant must stop before commit or integration and acknowledge with evidence:

```bash
bin/baton --db /tmp/baton.sqlite3 cancel-ack HO-YYYY-MM-DD-001 \
  --role backend \
  --claimed-by backend-main \
  --evidence "Stopped before commit; local changes retained for inspection."
```

The claimant first pauses and inspects `events` for the request reason. If review confirms that the existing work remains valid, an authorized planner/SM may restore the existing claim without a new claim:

```bash
bin/baton --db /tmp/baton.sqlite3 cancel-withdraw HO-YYYY-MM-DD-001 \
  --role sm \
  --reason "The implementation is compatible with the reviewed design."
```

The claimant resumes only after `handoff show` reports `in_progress`. A request tied to a cancelled or superseded CR cannot be withdrawn. If cancellation is confirmed, acknowledgement finalizes it and propagates it to blocked descendants. Use `cancel --force` only when the claimant cannot acknowledge. Unrelated queue branches remain unchanged. `stop` controls wait loops and is not job cancellation.

## Named Gate Flow

Use a named Gate when downstream work must be registered before its final dynamic predecessor exists:

```bash
bin/baton --db /tmp/baton.sqlite3 gate create planning-triage-complete \
  --role planning

bin/baton --db /tmp/baton.sqlite3 register \
  --title "QA after planning triage" \
  --role qa \
  --depends-on-gate planning-triage-complete \
  --objective "Verify the final planning scope." \
  --exit-criteria "QA evidence covers the approved scope."
```

The creator role owns the Gate by default. Repeat `--owner-role` on `gate create` when multiple roles may resolve it. Only an owner may release or cancel a Gate. An owner or a role with `gate.manage` may transfer ownership.

```bash
bin/baton --db /tmp/baton.sqlite3 gate release planning-triage-complete \
  --role planning \
  --evidence "Planning triage completed."

bin/baton --db /tmp/baton.sqlite3 gate transfer planning-triage-complete \
  --role sm \
  --owner-role architecture \
  --reason "Emergency transfer because the owner is unavailable."
```

Use `gate transfer` only for an explicit ownership decision. It replaces the complete owner set and records the actor, old owners, new owners, and reason. Gate cancellation cancels only blocked handoffs that require that Gate and their blocked dependency descendants.

Read `docs/gates.md` before operating Gates in a live project. It is the canonical guide for ownership defaults, joint ownership, emergency transfer, terminal states, cancellation propagation, audit, upgrades, and conflict limitations.

## CR Author Flow

CR Markdown is the editable request body. New CRs default to the branch-independent
`.baton/change-requests/` directory in the Baton control root. Baton owns workflow state,
synchronizes Markdown frontmatter, and hashes the body at submission and approval.

```bash
bin/baton --db /tmp/baton.sqlite3 cr create \
  --title "Upload policy" \
  --author-role planning \
  --reviewer-role sm

bin/baton --db /tmp/baton.sqlite3 cr submit CR-YYYY-MM-DD-001 --role planning
```

Use `cr show` to resolve and read the shared document from any source worktree:

```bash
bin/baton --db /tmp/baton.sqlite3 cr show CR-YYYY-MM-DD-001
```

When a reviewer requests revision, claim the generated handoff, edit the CR Markdown body, resubmit the CR, then finish the handoff.

```bash
bin/baton --db /tmp/baton.sqlite3 handoff show HO-YYYY-MM-DD-001
bin/baton --db /tmp/baton.sqlite3 claim HO-YYYY-MM-DD-001 --role planning
bin/baton --db /tmp/baton.sqlite3 cr resubmit CR-YYYY-MM-DD-001 \
  --role planning \
  --evidence "Acceptance criteria clarified."
bin/baton --db /tmp/baton.sqlite3 finish HO-YYYY-MM-DD-001 \
  --role planning \
  --evidence "CR resubmitted."
```

`finish` does not resubmit a CR. The CR state transition must use `cr resubmit`.

Revision handoffs always return to the CR author role. `cr request-revision --assign-back` may state that same role explicitly, but Baton rejects a different role because only the author may resubmit. The review reason is included in the handoff objective. Baton atomically replaces managed Markdown frontmatter and fails without overwriting the document when it detects a concurrent edit.

If a process crash leaves Markdown frontmatter inconsistent with SQLite, use `cr sync CR-ID` to restore only the managed header from authoritative DB state. It preserves the request body. `cr sync` refuses to hide a changed approved body.

## CR Reviewer Flow

Reviewer roles need `cr.review` plus the action-specific permission such as `cr.approve` or `cr.request_revision`.

The CR author role and reviewer role must be different. If an old CR is stuck because it has the same author and reviewer role, an SM/admin role with `cr.admin` must reassign or cancel it instead of editing SQLite directly.

```bash
bin/baton --db /tmp/baton.sqlite3 cr list --status submitted --reviewer-role sm
bin/baton --db /tmp/baton.sqlite3 cr wait-review --role sm --timeout 900
```

For a workstream-routed CR, the eligible concrete reviewer claims it before inspection and decision:

```bash
bin/baton --db /tmp/baton.sqlite3 cr wait-review \
  --role integration \
  --agent-id integration-api \
  --timeout 900
bin/baton --db /tmp/baton.sqlite3 cr claim-review CR-YYYY-MM-DD-001 \
  --role integration \
  --claimed-by integration-api
```

Only that claimant may approve, reject, or request revision. Use `cr release-review --reason ...` to yield an undecided submitted review before taking other Baton work.

Read `active_review_claimed_by` as current ownership only while status is `submitted`. `last_review_claimed_by` remains historical after a decision. The legacy SQLite and JSON `review_claimed_by` value is retained for compatibility, and `cr list --claimed-by` searches active submitted claims only.

Possible review actions:

```bash
bin/baton --db /tmp/baton.sqlite3 cr request-revision CR-YYYY-MM-DD-001 \
  --role sm \
  --reason "Acceptance criteria is unclear."

bin/baton --db /tmp/baton.sqlite3 cr approve CR-YYYY-MM-DD-001 \
  --role sm \
  --evidence "Ready for implementation."

bin/baton --db /tmp/baton.sqlite3 cr reject CR-YYYY-MM-DD-001 \
  --role sm \
  --reason "Out of scope."
```

Approval fails when the current body differs from the submitted hash. Request revision so
the author can resubmit the exact reviewed body. Do not edit an approved CR. `cr status`
and `cr show` report body integrity; implementation assignment, claim, finish, and final
implementation marking stop on an approved-body mismatch.

An existing approved CR migrated without a hash reports `legacy-unsealed`. Its assigned
reviewer must inspect and seal it before new implementation work:

```bash
bin/baton --db /tmp/baton.sqlite3 cr seal CR-YYYY-MM-DD-001 \
  --role sm \
  --evidence "Verified legacy approved body."
```

Administrative remediation:

```bash
bin/baton --db /tmp/baton.sqlite3 cr reassign-reviewer CR-YYYY-MM-DD-001 \
  --role sm \
  --reviewer-role architecture \
  --reason "Fix incorrect reviewer assignment."

bin/baton --db /tmp/baton.sqlite3 cr cancel CR-YYYY-MM-DD-001 \
  --role sm \
  --reason "The request was withdrawn."

bin/baton --db /tmp/baton.sqlite3 cr supersede CR-YYYY-MM-DD-001 \
  --by CR-YYYY-MM-DD-002 \
  --role sm \
  --reason "The approved contract changed incompatibly."
```

Use `--by-source-ref <immutable-ref>` instead of `--by <new-cr>` when a planner/SM has direct design authority and independent review is not required. `cr cancel` retires linked unfinished implementation work. `cr supersede` preserves the immutable old approval, records the replacement, cancels queued linked work, and requests cooperative cancellation of linked active work. Finished work remains evidence and needs an explicit remediation handoff when the replacement invalidates its result.

Approval does not automatically assign implementation. Use a separate implementation handoff when the reviewer decides work should proceed.

```bash
bin/baton --db /tmp/baton.sqlite3 cr create-handoff CR-YYYY-MM-DD-001 \
  --by-role sm \
  --role frontend \
  --title "Implement upload policy UI" \
  --objective "Implement the approved upload policy UI." \
  --exit-criteria "UI behavior matches the approved CR."

# Recover an existing finished general handoff with source_ref=cr:<CR-ID>.
bin/baton --db /tmp/baton.sqlite3 cr link-handoff CR-YYYY-MM-DD-001 HO-YYYY-MM-DD-001 \
  --role sm \
  --reason "Adopt the verified completed implementation."

# Record an explicit replacement after cancelling an invalid implementation route.
bin/baton --db /tmp/baton.sqlite3 cr supersede-handoff CR-YYYY-MM-DD-001 HO-OLD \
  --replacement HO-NEW \
  --role sm \
  --reason "HO-NEW replaces the cancelled implementation route."

bin/baton --db /tmp/baton.sqlite3 cr mark-implemented CR-YYYY-MM-DD-001 \
  --role sm \
  --evidence "Implementation handoffs finished."
```

`cr link-handoff` is a recovery command, not the normal assignment path. It requires the assigned reviewer to hold `cr.review` and `cr.assign_implementation`, plus an approved unchanged CR, an exact `cr:<CR-ID>` source reference, a finished non-blocking handoff, and effective commit evidence that is not `unresolved` or `legacy_unchecked`. It is audited, idempotent for the same link, rejects cross-CR implementation reuse, and performs no automatic backfill. `cr show` and `cr status` display a mechanically eligible adoption candidate only for an approved CR without an official implementation link. Use `--include-related-handoffs` to inspect all unlinked exact-source handoffs under a neutral label.

Both replacement jobs must be implementation handoffs of the same approved CR. The old job must be `cancelled`. `cr mark-implemented` accepts its audited replacement chain only after that chain reaches a `finished`, non-blocking handoff; unrelated cancelled jobs and blocking completed results still block closure.

## Agent Identity

Use a stable profile name before claiming work:

```bash
bin/baton --db /tmp/baton.sqlite3 agent init --role frontend --agent-id frontend-main
bin/baton --db /tmp/baton.sqlite3 agent show
```

Recommended profile names:

```text
sm
frontend-main
backend-main
qa-regression
ui-design-main
backend-design-main
devops-main
architecture-main
```

Do not rely on Codex thread IDs, turn IDs, or temporary files as the only long-lived identity.

The CLI uses identity in this order when claiming:

1. `--claimed-by`
2. `BATON_AGENT_ID`
3. `--agent-id-file` or `BATON_AGENT_ID_FILE`
4. bound responsible agent, or the role name only while the role is unbound

If multiple agents share one workspace, prefer explicit `--claimed-by <profile-name>` or `BATON_AGENT_ID=<profile-name>` so they do not accidentally share one local identity file.

## Opt-In Codex Peer Notification

`finish` immediately promotes each direct successor whose other handoff dependencies are finished and whose Gates are released. Inspect the workflow transition without assigning the work:

```bash
bin/baton handoff successors <finished-job>
```

The output reports each direct successor's status, required role, and current claimant. `unassigned` means exactly that: an `open` successor is available to its `target_role`, but it does not belong to the inspecting or finishing agent. Only a successful `claim` establishes the concrete worker.

Register an existing Codex task only when the project chooses peer notification:

```bash
bin/baton --db /tmp/baton.sqlite3 agent session-set \
  --role frontend \
  --agent-id frontend-main \
  --thread-id <codex-thread-id> \
  --model <model-id>
```

After `finish`, optionally inspect active Codex delivery candidates with `notify targets <finished-job> --role <role> --from-agent <profile>`. For an already-open handoff without a real predecessor edge, use `notify candidates <ready-job>` instead of inventing a dependency. If the target role is stopped by the applicable project-local global or role control, including shift expiry, candidate inspection returns `outside_shift`; do not send a host message. The handoff remains `open` and becomes discoverable when its role resumes.

Send one candidate task the handoff ID and instructions to run `handoff show` and `claim`, then immediately record `notify record <ready-job> --status sent|failed`. A successful record rechecks the target shift. Baton stores `sent` for compatibility but displays it as `host_accepted`: it confirms only that the host accepted the follow-up, not that the recipient read or claimed it. Use `notify status <ready-job>` to derive unclaimed, stale, or claimed state and obtain the latest notification ID. If it becomes stale while still open/unclaimed, send at most one follow-up to the same active, idle recipient during its shift, then record it with `notify retry <ready-job> --notification <id> --reason stale_unclaimed --status sent|failed`. Failed recovery consumes the allowance. Afterward, or for unavailable and non-Codex hosts, use the recipient's normal `wait`/`watch` loop. Do not create a new task or broadcast repeatedly.

`notify list` defaults to unlimited newest-first output. For a bounded recent delivery audit, add `--limit <count>`; use explicit `--order oldest` for chronological history. Exclusive `--after-id` and `--before-id` cursors, `--recovery-only`, `--job`, and `--status` can be combined and apply equally to text and JSON output.

## Milestone And Shift Usage

Milestones are optional planned-activity boundaries. Existing handoffs without a milestone remain compatible. Choose one execution profile before registering work:

- Time-only: use a global or role shift without an active milestone.
- Milestone-only: create the default `milestone` mode and use finite operational shifts as renewable safety leases.
- Hybrid: create the milestone with `--mode hybrid --duration <duration>` so approved closure and the global deadline are competing boundaries.

```bash
baton milestone create --title "M4 planned activities" --role planning
baton shift start --all
baton register \
  --title "M4 implementation" \
  --role backend \
  --milestone MS-YYYY-MM-DD-001 \
  --objective "Implement the accepted M4 scope." \
  --exit-criteria "Required implementation and tests pass."
```

For hybrid execution, do not start the global shift separately:

```bash
baton milestone create --title "M4 planned activities" --role planning \
  --mode hybrid --duration 4h
```

Inspect status without mutation. Both readiness commands exit `2` while blockers remain:

```bash
baton milestone list
baton milestone show MS-YYYY-MM-DD-001
baton milestone status MS-YYYY-MM-DD-001
baton milestone close MS-YYYY-MM-DD-001 --check
```

An empty queue is not completion. During an active shift, agents follow their current waiting mode without inventing additional tests or cleanup. All linked handoffs are required; cancellation, unfinished lifecycle state, unresolved failure review, pending Gate, non-implemented implementation CR, or unresolved blocking outcome prevents closure. `READY_FOR_PLANNER_CLOSE` means those mechanical blockers are clear; it tells the authorized planner LLM to compare the registered plan with the evidence and decide whether every planned activity is complete.

```bash
baton milestone close MS-YYYY-MM-DD-001 \
  --role planning \
  --evidence "All registered planned activities and required checks completed." \
  --end-shift all
```

Closure requires `milestone.close` and stops `all` atomically. Schema v16 grants create and close to `planning` and `sm` by default; schema v17 adds the execution mode. The planner should close as soon as the planned activities are complete instead of consuming the remaining shift, while reporting that user validation or release approval is still pending when applicable. In milestone-only mode, shift expiry pauses new execution while leaving control-plane closure available. In hybrid mode, global deadline expiry also blocks ordinary closure until an authorized explicit `shift extend --all` or `shift start --all`. Already-claimed work may report completion, but that report never auto-closes or auto-extends the milestone.

## Wait Usage

Each agent chooses a waiting mode for its own session within project policy. Two sessions in the same project can use different modes. Check `shift status --role <role>` before waiting or claiming after a notification.

- **Host messages.** Use this when peer notification is enabled and each expected handoff or CR can reliably wake the current registered session. Inspect ready work and any assigned reviews before ending the turn. Process ready work and resolve any active claim first. Leave the session available for a new message. When it arrives, inspect the referenced Baton record and claim eligible work under your own identity.
- **Baton polling.** Use this for queues that can receive work without a notification, including directly submitted CRs without an alert path, and when host delivery is unavailable or unreliable. Choose `wait` for handoffs, `cr wait-review` for CRs, or `watch` for both.

Bounded polling examples:

```bash
bin/baton --db /tmp/baton.sqlite3 wait --role frontend --timeout 900
bin/baton --db /tmp/baton.sqlite3 cr wait-review --role sm --timeout 900
bin/baton --db /tmp/baton.sqlite3 watch --role planning --timeout 900 --explain
```

Use `watch` for planner/SM roles that receive both kinds of work. It checks assigned CR reviews first and then ready handoffs; a role without `cr.review` uses it as a handoff-only wait.

`next` checks the handoff queue once and exits. `finish` immediately promotes eligible direct successors to `open`; `wait`, `watch`, and `promote-ready` retain reconciliation for previously written or externally restored state.

No-op polling is silent. CLI output is produced for a ready job, an actual promotion or cancellation, timeout, or stop result. A worker must not relay an ordinary timeout as a user-facing update while its shift remains active.

Avoid `--timeout 0` unless the user explicitly asks for a forever-wait experiment. After exit `2` or a work report, check the shift and reassess the waiting mode. While polling still applies, repeat bounded waits silently. Report once for ready work, claim/finish transitions, stop or shift expiry, errors requiring intervention, or an explicit status request.

A message may remain queued while a foreground wait occupies the current turn. If the host allows interrupting the agent's own waiter, end that call through the host's tool controls and handle the message. Otherwise reassess as soon as the call returns. Choose a shorter `--timeout` on the next call when you need to regain control sooner. Use `baton stop` for role or project workflow control and keep the existing shift when switching between waiting modes.

If a required upstream handoff or Gate is cancelled, Baton recursively cancels blocked dependent handoffs in that dependency branch. Independent queue branches remain available. Cancelled handoffs do not become ready and must not be reopened by agents.

`--interval` defaults to `auto`. Automatic mode counts active handoff, CR, and combined watchers in the same database and targets `min(30, 3 * active waiters)` seconds with a small stable jitter. Use `--interval N` only for an explicit fixed override; `N` must be at least 1. Fixed waiters remain part of the active count used by automatic waiters.

## Shift Usage

Inspect the applicable global and role controls before the first long-running worker loop:

```bash
bin/baton --db /tmp/baton.sqlite3 shift status --role frontend
bin/baton --db /tmp/baton.sqlite3 shift start --role frontend
bin/baton --db /tmp/baton.sqlite3 shift extend --role frontend
```

`shift start` defaults to `4h`; `shift extend` defaults to `1h`.

If no applicable shift deadline exists and no applicable scope is stopped or expired, start the default role shift. Preserve an existing active deadline. Do not restart, extend, or resume an expired or stopped scope without explicit user or SM authorization.

Use the global scope for a shared project operating window:

```bash
bin/baton --db /tmp/baton.sqlite3 shift status
bin/baton --db /tmp/baton.sqlite3 shift start --all
bin/baton --db /tmp/baton.sqlite3 shift extend --all
bin/baton --db /tmp/baton.sqlite3 shift end --all --reason "End of day"
```

Global and role scopes are cumulative: either can stop the role, and changing one does not clear the other.

When a shift expires, Baton stops future waits and claims for that scope. Finish already-claimed work normally, then check `shift status` before re-entering a wait loop.

## Stop And Resume

Wait loops stop when SM or the user sets a control flag:

```bash
bin/baton --db /tmp/baton.sqlite3 stop --role frontend --reason "Pause frontend"
bin/baton --db /tmp/baton.sqlite3 stop --all --reason "End of day"
```

Resume before starting new waits:

```bash
bin/baton --db /tmp/baton.sqlite3 resume --role frontend
bin/baton --db /tmp/baton.sqlite3 resume --all
```

Check control state:

```bash
bin/baton --db /tmp/baton.sqlite3 control status
```

Stopping wait loops must not be treated as cancelling handoff jobs. It only controls whether waiting agents should keep polling.

`resume` clears manual stops. If the shift has expired, extend or restart the shift before starting another wait.

`stop` writes the stop flag immediately, but a running wait exits only when it next checks the flag. Automatic mode can take up to about 30 seconds when many waiters share the database.

## Single Responsible Agent and Declared Write Boundaries (0.7.0.dev4)

A project role has exactly one responsible agent identity, and one agent identity belongs to one role. This supersedes the earlier multiple-agent-per-role and multi-role-agent policy. Roles remain task-scope and permission boundaries. For parallel independent work, define distinct roles with non-overlapping declared write paths and explicit handoffs; serialize shared integration ownership. Workstreams may label domains handled by the same responsible agent, but cannot select additional agents within its role.

Configure the contract before assigning source modifications:

```bash
baton role boundary-set backend --agent-id backend-main \
  --scope "Backend implementation; UI and shared integration are excluded" \
  --write-path src/backend
baton role boundary-list
baton register --title "Implement backend change" --role backend \
  --objective "Implement the approved API change" \
  --exit-criteria "Required checks and revision evidence are recorded" \
  --write-path src/backend/api.py
```

`boundary-set` never replaces another responsible identity. Without explicit configuration, the first successful session registration, workstream registration, claim, or review decision binds the role to its agent, with no declared write paths. Role-only claim/report calls resolve to the bound owner when no explicit identity or identity file is supplied. Prefer explicit `BATON_AGENT_ID`. Blank scopes, traversal, absolute paths, globs, protected control paths, and write prefixes overlapping another role are rejected. Prefix comparison conservatively uses NFC Unicode normalization and case folding to reject case aliases on macOS; this may also reject case-distinct Linux paths. Empty write paths declare read-only work. `cr create-handoff --write-path` uses the same write declaration contract. Registration checks the paths against the role boundary and claim rechecks them after policy changes. Historical handoffs without a declaration are `legacy_undeclared` and cannot be newly claimed until authorized `handoff declare-writes` review. Explicit empty declarations are `read_only`; no historical grant is inferred. Boundaries cannot change while the role owns active work or an execution reservation.

These are hard checks on Baton metadata/transitions, not a filesystem sandbox. Baton cannot prevent shell commands, symlink aliases, direct database edits, or an independently running CLI from writing files. Protected control-path rejection only rejects delegation declarations. `scope` is an operator-readable task contract, not semantic verification or a read-access control. Actual file protection requires an executor with isolated workspaces and OS-enforced access; that executor is not implemented here.

For cooperative multi-device execution, reserve a role slot before starting its CLI process:

```bash
baton agent execution-acquire --role backend --agent-id backend-main \
  --device-id mac-mini --session-id cli-session-1 --process-id process-instance-1
# Keep the returned token. Supply it before the subcommand, or via BATON_EXECUTION_TOKEN.
baton --execution-token <token> claim HO-... --role backend --claimed-by backend-main
baton --execution-token <token> finish HO-... --role backend --evidence "Required evidence"
# After work is drained and an operator verifies the old process stopped:
baton agent execution-release --role backend --token <token> \
  --stopped-evidence "Old process stop verified"
baton agent execution-list
```

Only one active slot per role can commit in the same authoritative project DB. Tokens fence claim, finish/fail/cancel acknowledgement, CR review ownership/decisions, session registration and workstream additions while a slot is active. Notification delivery records do not execute receiver work and do not require its token. Release rejects active handoffs/reviews and requires a matching token plus operator stop evidence. The slot never expires or automatically transfers; a later acquisition increments generation. Session/thread metadata and process/device identifiers are declarations, not OS liveness checks. A token is a cooperative reservation identifier, not authentication. Direct callers without a slot retain local operation, so this is not a guarantee that all CLI processes participate. A real cross-device adapter must use one authority and this reservation protocol; separate DB copies cannot coordinate.

Restart/resume/device movement preserves `agent_id`, changes runtime process/device/session metadata as appropriate, and requires reconciliation and old-process stop before releasing/reacquiring. Both endpoint replacement and `agent session-end` are rejected while a reservation is active, even with its token; release first. Updating the same endpoint requires the matching token. There is no process-kill, expiry takeover, agent transfer, gateway, scheduler, or Codex invocation in this implementation.

Migration 18 preserves unambiguous live identities and adds boundaries with empty write grants. Multiple identities in one role, or one identity in multiple roles, across active endpoints, workstream registrations, active handoffs or submitted review claims cause migration to fail transactionally with a conflict report. Nothing is deleted or merged. Keep the previous compatible Baton to drain/review conflicting project data; no automatic repair or direct DB editing is prescribed.

## Delegation Safety (0.7.0.dev4)

Schema 19 adds CR-body-only revision grants and distinguishes legacy undeclared handoffs from explicit read-only work. New CR review claims respect global/role stop and shift expiry; already-claimed decisions and release remain possible afterward. Reviewer and author submit/resubmit commands honor explicit identity, environment/file identity, then bound-owner fallback. Endpoint termination is blocked during an active execution reservation. Upgrade preflight rehearses migrations in memory and reports reservations and conflicts without leaking tokens. Read the [upgrade guide](upgrade-guide.md) before migrating or revising project `AGENTS.md`. Automatic delegation, parent/child project management, and a server/gateway remain development plans, not available features.
