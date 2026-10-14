# Agent Bootstrap: Installed Baton

Use this guide when an agent must verify or initialize a project that uses a pipx-installed Baton command.

## Authority Rules

- Do not install, upgrade, pin, unpin, or uninstall Baton without explicit user or project-owner approval.
- Prefer an exact release tag or commit. Use a moving branch only when the user explicitly requests development validation.
- A pipx installation is shared by every project owned by the same operating-system user. Treat version changes and uninstall as cross-project operations.
- Do not edit Baton SQLite files directly.

## Delegation Policy

- While operating under Baton, do not create subagents, child tasks, parallel agent sessions, or delegated background agents.
- Do not use thread-creation tools to delegate Baton work.
- Delegate work only by registering Baton handoffs for configured project roles.
- A planner may register independent handoffs for parallel execution, but must not create or invoke the agents that execute them.
- When the project explicitly enables opt-in Codex peer notification, an agent may send a follow-up to an existing task recorded by `agent session-set`. The message must name a ready Baton handoff, and the receiver must inspect and claim it; notification is not permission or delegation state.
- Record each ordinary host-message attempt with `notify record` and the one allowed stale recovery with `notify retry`. A failed or unavailable endpoint falls back to `wait`/`watch`.
- If no eligible role is available, wait or report the blocker to the SM or user. Do not bypass Baton by creating a subagent.

Baton cannot disable tools provided by the agent host. The project `AGENTS.md` or equivalent host policy must repeat this rule when technical enforcement is required.

## Command And Project Checks

Run these checks before operating workflow state:

```bash
command -v baton
baton --version
pwd
```

Use command help for syntax and options. Use guides for role behavior and operational policy:

```bash
baton help
baton help project migrate
baton guide show upgrade
baton guide show changelog
baton guide show worker
```

The default database is `<project-root>/.baton/baton.sqlite3`, selected by the nearest ancestor containing `.baton/project.json`. Git is not consulted. For an existing project, verify the resolved marker, DB, schema, and recorded migration version:

```bash
baton project info
```

Treat `last_migrated_with_baton_version` as diagnostic history, not compatibility authority. `cli_schema_compatible=true` means this CLI understands the database; `database_schema_current=true` and `workflow_commands_ready=true` are required for normal workflow commands. When `migration_required=true`, keep agents stopped and migrate first.

For isolated Git worktrees, do not initialize each checkout. Set `BATON_DB` to the one
branch-independent control database, set `BATON_WORKSPACE_ROOT` to the current checkout,
and confirm that every project agent reports the same database path:

```bash
export BATON_DB=/absolute/path/to/project-control/.baton/baton.sqlite3
export BATON_WORKSPACE_ROOT="$PWD"
baton project info
```

If `project info` reports a configured VCS provider, read the project `baton.toml` and the version-matched Git guide, then inspect the workspace before claiming work:

```bash
baton guide show git
baton workspace check
```

For a new project, confirm the intended directory before initialization. `baton init` makes the current directory the root; use `baton init --project-root PATH` from elsewhere.

If a marker exists but its database is missing, do not initialize a replacement. Baton rejects this state so workflow history can be restored from backup.

If no database exists and the project is new, initialize it only with user or SM approval:

```bash
baton init
baton migrate --check
baton project info
```

If an existing `.baton/baton.sqlite3` has no marker, Baton can discover it from descendants. `baton init` adopts a current in-place DB by adding the marker, while `baton migrate` adds it after a required schema upgrade. If the database is elsewhere or in a legacy tool layout, inspect a migration plan instead of creating an empty DB.

## Existing Database Migration

Check the standard project path and supported legacy tool layouts without writing:

```bash
baton project migrate --check
```

If discovery fails, provide the known existing database path:

```bash
baton project migrate --check --source-db /path/to/existing/baton.sqlite3
```

The check rehearses migration on an in-memory copy and prints a `plan_token`. Review the source, target, schema versions, pending migrations, layout move, active waiter count, in-progress handoff count, and global stop state. Do not apply when the source or target is unexpected.

Finish or cancel in-progress handoffs, stop Baton workers, and set the project-local global maintenance stop. Then rerun the check because the stop changes the plan token:

```bash
baton stop --all --reason "Baton migration"
baton project migrate --check
```

Repeat the same path options and pass the exact token from that final check:

```bash
baton project migrate --apply --plan-token <token>
```

For an explicit source path:

```bash
baton project migrate --apply \
  --source-db /path/to/existing/baton.sqlite3 \
  --plan-token <token>
```

The apply command rechecks the source. It refuses a stale token, active waiters, in-progress or cancel-requested handoffs, a layout move without global stop, an incompatible database, or a distinct existing target. It creates a SQLite backup before changing schema or moving layout and installs the project marker. For a layout move, it atomically redirects the legacy path to the canonical database with a relative symlink; the original content is retained in `.baton/backups/`.

After migration:

```bash
baton migrate --check
baton status
baton-report summary
```

Normal workflow commands do not migrate schemas automatically. A `database migration required` error is an operator action: keep workers stopped, run `baton migrate`, verify with `baton migrate --check`, and then resume the intended scopes.

### Schema v17 Development Upgrade Notice

Baton `0.7.0.dev5` uses schema v20. Schema v20 adds opt-in durable dispatch bookkeeping; read `baton guide show dispatch`. Schema v18 adds single-agent role boundaries and cooperative execution reservations; conflicting live/routing identities are rejected without merging. Schema v16 added optional milestone records, required milestone-handoff links, milestone audit events, and `milestone.create`/`milestone.close`. Schema v17 adds `milestone` and `hybrid` execution modes. Migration preserves custom role grants, every existing workflow row, and existing shift controls; schema-v16 milestones become conservative `milestone` mode.

Before replacing an executable used by active projects, complete `upgrade preflight` with the old compatible version. After installing this development build in an isolated environment, migrate each test project separately:

```bash
baton guide show upgrade
baton migrate
baton migrate --check
baton project info
baton role permission-list planning
baton role permission-list sm
```

Review project `AGENTS.md` before resuming. Record whether execution is time-only, milestone-only, or hybrid. Milestone-linked work always requires a finite operational shift. Hybrid creation uses `milestone create --mode hybrid --duration <duration>` and requires an active global deadline for claims and closure. Require explicit `register --milestone` links, read-only `milestone close --check`, and authorized closure with `--end-shift all`. State that `READY_FOR_PLANNER_CLOSE` asks the planner LLM to judge whether the registered planned activities are complete, and that this operational closure does not replace user validation or release approval. Existing projects that do not use milestones retain unlinked handoff behavior. Do not run this development migration against a project that must still be opened by Baton 0.6.0 or the schema-v16 development build; older Baton correctly rejects schema v19 as newer.

### Schema v15 Stable Upgrade Notice

Installing a shared pipx executable does not modify any project database. Baton `v0.6.0` uses schema v15. Each existing project owns its own database and must be checked separately from that project's root. RC8 or RC9 schema v14 projects require migration 15 before workflow commands resume. The additive migration preserves notification and workflow rows, converts each existing non-null `outcome_cr_id` into the first ordered outcome link, and adds bounded notification observations. It does not infer additional CR links or receiver-side execution results.

Before replacing the executable, run the read-only preflight with the currently compatible Baton. It returns exit `0` only when the project has a global maintenance stop and no active waiter, handoff, cancellation acknowledgement, or claimed CR review:

```bash
baton upgrade preflight
baton stop --all --reason "Baton upgrade"
baton upgrade preflight
```

Drain every listed object and repeat preflight until it reports `READY`. Only then replace the executable. Read the release-specific guide before changing project instructions or resuming:

```bash
baton guide show upgrade
baton migrate
baton migrate --check
baton resume --all
```

`baton migrate` writes a validated backup under `.baton/backups/` before applying schema v15 transactionally. Schema v15 retains schema v14 notification recovery metadata, schema v13 completion evidence, and every existing workflow row. It adds ordered outcome-CR relationships and append-only notification observations.

If the executable was replaced too early, the new Baton can still run `upgrade preflight` and `project info` against a known older schema and print compatibility and blocker details, but workflow transitions must be drained with the previous compatible Baton. Do not resume with an older Baton executable after schema v15 is applied. When multiple projects use the same pipx installation, repeat preflight, `guide show upgrade`, and the project-local database migration for each project; there is no global database migration command.

Schema v15 grants `notification.observe` only to `planning` and `sm`. It also keeps `handoff_jobs.outcome_cr_id` as the first-link compatibility projection while `handoff_outcome_crs` becomes the complete ordered relationship set. Review project role grants after migration; do not grant observation authority to workers by default.

Schema v13 grants `handoff.evidence_correct` to `planning` and `sm`. This permission appends an audited correction to a finished job; it never rewrites the original completion evidence.

Schema v7 introduces `failed` handoffs and `handoff.register`. Existing projects retain prior registration behavior because migration grants `handoff.register` to every active role already present. Review those grants after migration and use `role permission-remove <role> handoff.register` when registration should remain centralized in `sm` or `planning`.

Schema v8 adds submitted and approved CR body hashes. It does not guess an approval hash
for an existing approved CR. The assigned reviewer must inspect it with `cr show` and run
`cr seal` before creating or claiming new implementation work from that legacy CR.

## Role Guides

Read the appropriate installed guide before starting role work:

```bash
baton guide show worker
baton guide show planner
```

- `worker`: wait, claim, finish/fail, CR review, shift, and reporting behavior.
- `planner`: parallel safety, reconciliation handoffs, combined `watch`, Gate planning, failure decisions, and approved-design replacement.

Before a worker's first wait, require it to inspect `shift status --role <role>`. A worker may create the default `4h` role shift only when no applicable deadline or stopped/expired scope exists. Existing active deadlines are preserved, and expired or stopped role/global scopes require explicit user or SM authorization before restart, extension, or resume.

Require planner/SM roles that receive both CR reviews and handoffs to use `watch` rather than alternating long independent waits unless push-first conditions are satisfied. A reachable Codex planner may end its current turn without a CLI waiter when it owns no active handoff or review, every expected return path is an explicit planning handoff, and every producer can notify its active session. This is addressable idle, not a Baton workflow state. CR monitoring, unassigned role work, non-Codex hosts, stale endpoints, and notification failures retain the polling fallback. Require every active claimant to inspect its handoff before commit, integration, and completion. On `cancel_requested`, the claimant pauses and inspects the reason; it resumes only after an authorized `cancel-withdraw` restores `in_progress`, or uses `cancel-ack` after cancellation is confirmed. It must not report `finish` or `fail` while cancellation is requested.

Project `AGENTS.md` should require these guides and define the assigned role. If a command, version, path, migration plan, or authority decision is unclear, stop and ask the user or SM instead of guessing.

After every Baton version change, the SM or project owner must read `baton guide show upgrade` and every newer entry from `baton guide show changelog`, compare the required actions with the project `AGENTS.md`, and update project instructions when commands or agent behavior changed. Baton reports this action after migration but never edits `AGENTS.md` automatically.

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

Schema 19 adds CR-body-only revision grants and distinguishes legacy undeclared handoffs from explicit read-only work. New CR review claims respect global/role stop and shift expiry; already-claimed decisions and release remain possible afterward. Reviewer and author submit/resubmit commands honor explicit identity, environment/file identity, then bound-owner fallback. Endpoint termination is blocked during an active execution reservation. Upgrade preflight rehearses migrations in memory and reports reservations and conflicts without leaking tokens. Read the [upgrade guide](upgrade-guide.md) before migrating or revising project `AGENTS.md`. Schema 20 adds optional dispatch bookkeeping, not automatic host messaging. Actual delegation, parent/child management, and a server/gateway remain development plans.

## Host-assisted Receipts (0.7.0.dev5)

Read `baton guide show dispatch` before opting in. A sender needs handoff.register and a matching reservation
token; the recipient needs its own reservation. Configure one ready handoff/attempt, prepare, then begin once
after current host idle/endpoint and direct human authorization checks. Prepare alone never permits sending.
Record actual host results; unknown or sending after crash is not permission to resend. Never use ordinary
notify record/retry for a dispatch-owned attempt, including dispatch_prepared/sending/unknown/rejected candidates.
Reconcile unresolved receipts before either role's execution release, endpoint/boundary change, migration or upgrade.
Receivers use only their own token to claim/report; never put tokens in a wake-up hint or audit reference.
Host accepted/final and completion_reported do not approve evidence or release Gates/milestones. No App transport is installed.
