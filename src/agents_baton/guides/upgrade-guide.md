# Baton Upgrade Guide

This guide is bundled with the installed Baton package. Read it after every executable update and before resuming agents. It records release-specific behavior that may require database migration, operating-guide review, or changes to the consuming project's `AGENTS.md`.

## Safe Upgrade Sequence

Run the preflight with the currently installed executable before replacing it:

Older preflight versions cannot diagnose checks added by a newer candidate. Also run the
candidate executable's read-only `--db <project-db> upgrade preflight` from an isolated source
or venv before replacing a shared installation. This does not migrate the DB. Keep the previous
compatible executable available to drain existing activity and resolve reported conflicts.

```bash
baton stop --all --reason "Baton upgrade"
baton upgrade preflight
```

Drain every reported waiter, active handoff, cancellation acknowledgement, claimed CR review, and execution reservation. Verify the old process has stopped before releasing a reservation. Repeat preflight until it reports `READY`, including a successful in-memory migration rehearsal. Then update the executable and run these commands from each Baton project root:

```bash
baton --version
baton guide show upgrade
baton guide show changelog
baton migrate
baton migrate --check
baton project info
```

Review this guide, the bundled changelog entries newer than the project's previous version, and the version-matched bootstrap, worker, or planner guide before updating project instructions and explicitly resuming the applicable shifts. A shared pipx update never migrates every project automatically.

## Current Stable Release: 0.7.0

Baton 0.7.0 upgrades 0.6.0 project databases from schema 15 to 20. Run the safe upgrade sequence
above with the previous compatible executable available. Migration rehearses role ownership
and rejects conflicting live or routing identities. Review shared or multi-role identities before
migration, and review pending legacy handoffs for explicit write declarations before reclaiming them.

Schema 20 adds default-off per-handoff/attempt dispatch scopes, durable receipts and events, and
a nullable link to legacy notifications. Read `baton guide show dispatch` for the caller's
workflow and the supported uses of local Codex `queue` and optional `queue --resume`.
Reconcile prepared/sending/unknown receipts before releasing either role's execution or moving/upgrading the DB.
Preflight reports unresolved receipts without tokens and migration/apply refuses them. Unknown is never a resend instruction.
Existing notify remains available for unowned attempts; dispatch-owned attempts must use dispatch record/status.
The sender invokes the host transport and keeps the queue message ID as the acceptance reference.

This release includes schema v16 milestone foundations, schema v17 execution-boundary modes, schema v18 single-agent role boundaries, and schema v19 delegation safety contracts.

- `milestone create/list/show/status/close` manages one open project milestone and its audit history.
- `register --milestone` links required handoffs. Historical and unlinked handoffs are not changed.
- Linked work requires an active finite global or target-role shift for `next`, `claim`, and successful peer-notification delivery.
- `milestone close --check` is read-only and returns exit `2` with blockers. `READY_FOR_PLANNER_CLOSE` asks the planner LLM to decide whether the registered planned activities are complete; it is not automatic product acceptance.
- Actual closure requires `milestone.close`, explicit evidence, and `--end-shift all`; milestone completion and the global stop commit atomically.
- Migration v16 adds milestone tables and grants `milestone.create` and `milestone.close` to `planning` and `sm`. It preserves existing workflow data, permissions, and controls.
- Migration v17 adds `milestones.execution_mode` and maps every schema-v16 milestone to conservative `milestone` mode without changing existing shift controls.
- `milestone create` defaults to `--mode milestone`. It has no project hard deadline but still requires finite operational shifts for linked work.
- `milestone create --mode hybrid --duration <duration>` creates the milestone and its finite global deadline atomically. Ordinary close is blocked after that global deadline until an authorized explicit extension or restart.

After upgrading a stopped project, run:

```bash
baton migrate
baton migrate --check
baton role permission-list planning
baton role permission-list sm
baton milestone list
```

Do not downgrade that migrated database to Baton 0.6.0 or a schema-v16 development executable. Add the milestone operating rules from the worker and planner guides to project `AGENTS.md` before enabling milestone-linked work. Require the authorized planner to choose time-only, milestone-only, or hybrid operation explicitly, close early when the planned scope is complete, stop the remaining shift, and report user validation or release approval separately.

## Delegation Safety Migration (Schema 19)

Migration 19 adds `handoff_cr_body_grants` without changing migration 1-18, existing identities,
write declarations, workflow history, or controls. Older executables cannot open schema 19;
keep the old executable and a pre-upgrade backup if recovery requires the previous schema.

- `cr request-revision` creates a body-only grant for that CR's author-role handoff. Inspect
  `handoff show` for `write_declaration: cr_body_only` and `cr_body_grant`. Edit only the indicated
  CR body, never managed frontmatter or the DB. Claim rechecks the current CR/revision link.
  Resubmit with the author identity, then finish the already-claimed revision handoff.
- Existing missing declarations remain `legacy_undeclared`; they are not equivalent to new
  `read_only` declarations. New claims are refused until a role with `handoff.register` explicitly
  reviews them. Set the target role's write boundary first when source edits are needed.
  Active/finished/cancelled handoff contracts cannot be changed; existing claims may still report.
- New review claims respect stop/deadline. Existing claimed review decisions and release remain
  permitted after expiry. Caller identity is checked; a different identity is never replaced by
  the bound owner. `--claimed-by` is available on reviewer actions and author submit/resubmit.
- Active execution reservations prevent endpoint termination/replacement and migration apply.
  Preflight lists reservations without tokens, rehearses migration on an in-memory copy, and
  returns NOT READY for activity or migration conflicts. Do not automatically delete/merge identities.

Pending legacy examples (operator review, not automatic grants):

```bash
baton handoff declare-writes HO-... --role sm --reason "Reviewed source contract" \
  --write-path src/backend/api.py
baton handoff declare-writes HO-... --role sm --reason "Reviewed read-only audit" --read-only
# For an existing current revision handoff linked to this CR only:
baton handoff declare-writes HO-... --role sm --reason "Reviewed revision body" --cr-body CR-...
```

These are declaration/DB checks, not a filesystem sandbox. A CR-body grant does not grant
general `.baton/` access or write prefixes. Already-submitted/cancelled revision grants cannot
authorize a new claim. No server, automatic dispatch, automatic reservation expiry, or takeover
is introduced. A future automatic adapter must acquire a reservation and supply its token;
manual no-reservation CLI operation remains compatible.

## Previous Stable Release: 0.6.0

Baton 0.6.0 upgrades project databases from schema v14 to v15. Keep the project stopped, run the normal preflight before replacing the executable, and run `baton migrate` separately in every project before resuming agents. The additive migration preserves all workflow rows, backfills each existing non-null `handoff_jobs.outcome_cr_id` as the first ordered outcome link, and grants the newly introduced `notification.observe` permission only to `sm` and `planning`.

Changes from RC9:

- Repeat `finish --outcome-cr <CR-ID>` to record every CR associated with one completed result. The first value remains available through the legacy `outcome_cr_id` field.
- Use `handoff outcome-cr-link <JOB> --cr <CR-ID> --role <ROLE> --reason <TEXT>` only when an authorized reviewer discovers another blocker after completion. It requires `handoff.evidence_correct`, appends a relationship and audit event, and never rewrites earlier links.
- `status`, `handoff show`, `handoff list`, and `baton-report summary` now evaluate every linked outcome CR. A blocking result is resolved only when all linked CRs are `implemented`.
- Use `notify observe` only for a verified terminal receiver-side result after a host-accepted notification. The command requires `notification.observe`, stores only fixed result and reason-class values, and does not modify delivery, recovery, claim, or handoff state.

Examples:

```bash
baton finish HO-... --role qa --evidence "..." --outcome fail --blocking \
  --outcome-cr CR-...-001 --outcome-cr CR-...-002
baton handoff outcome-cr-link HO-... --cr CR-...-003 \
  --role planning --reason "Independent blocker found during review."
baton notify observe HO-... --notification 42 --role planning \
  --result execution_failed --reason-class policy_blocked
```

Allowed observation results are `execution_failed`, `execution_cancelled`, and `recipient_unreachable`. Allowed reason classes are `policy_blocked`, `host_error`, `timeout`, `cancelled`, and `unknown`. Do not put raw host errors, prompts, or secrets in Baton; this command intentionally has no free-form detail option. One notification accepts at most one observation.

## 0.6.0 Stable Monitoring

The stable release passed the complete automated suite, including isolated pipx lifecycle, schema v14-to-v15 migration, multi-project isolation, multi-CR blocker projections, and bounded notification observations. Continue monitoring representative projects for data loss, migration or compatibility failure, dependency-order inversion, duplicate claim, CR integrity failure, incorrect blocker resolution, conflicting observation records, or another state-safety defect. Apply future fixes through a patch release rather than moving the `v0.6.0` tag.

## Project AGENTS.md Review

Baton does not edit a consuming project's `AGENTS.md`. The SM or project owner must review it after an upgrade. At minimum, keep equivalent rules for the following:

```markdown
## Baton Workflow
- Before Baton work, run `baton --version` and read `baton guide show bootstrap`.
- Workers must follow `baton guide show worker`; planning or SM agents must also follow `baton guide show planner`.
- After a Baton update, read `baton guide show upgrade` and `baton guide show changelog`, run the required project-local migration checks, and update this file when agent behavior changed.
- Do not create subagents, child tasks, parallel agent sessions, or delegated background agents while operating under Baton. Delegate only through registered Baton handoffs.
- Treat host messages as hints. Inspect and claim the referenced Baton work before editing.
- Record every attempted host message immediately. Use only one controlled stale recovery and fall back to `wait` or `watch` afterward.
- For opt-in dispatch, follow `baton guide show dispatch` and reconcile uncertain results before moving execution or migrating. Use automatic CLI resume only for authorized targets that can reuse their own execution token.
- Repeat `finish --outcome-cr` for every known blocker; only planning/SM may append a later blocker link under `handoff.evidence_correct`.
- Only planning/SM records verified receiver-side failures with `notify observe`; use fixed classifications and never store raw host errors.
- For milestones, treat `READY_FOR_PLANNER_CLOSE` as a planner review signal. Close when all registered planned activities are complete, stop the remaining shift, and keep user validation or release approval as a separate decision.
```

Project-specific role names, workstreams, approval authority, Git policy, shift authority, and notification opt-in rules still belong in the project's own instructions. Do not replace stricter project policy with this generic block.

## Release Review Checklist

After each future Baton update:

1. Compare `baton --version` with the version required by project policy.
2. Read this bundled upgrade guide, every newer changelog entry, and the relevant role guide.
3. Complete project-local migration and compatibility checks.
4. Review `AGENTS.md` for changed commands, lifecycle rules, authority, and prohibited behavior.
5. Verify one representative status, CR, handoff, and notification workflow before resuming all agents.
6. Resume only by explicit user or SM authority.

If the guide, executable, database schema, or project instructions disagree, keep the project stopped and ask the user or SM. Do not guess or silently rewrite workflow state.

## Single Responsible Agent and Declared Write Boundaries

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
