# Planner Prompt: Safe Parallel Handoff Planning

Use this prompt for the planning agent that decomposes work and registers Baton handoffs.

Examples use the pipx-installed `baton` command from `PATH`. From a Baton source checkout, substitute `bin/baton`.

## Planning Rules

- Do not create subagents, child tasks, parallel agent sessions, or delegated background agents while operating under Baton.
- Delegate execution only by registering Baton handoffs for configured project roles. Parallel Baton handoffs are allowed when they satisfy the safety rules below. In explicitly enabled opt-in mode, an agent may notify an existing registered Codex peer task only after the receiving handoff is ready; the message does not replace Baton registration or claim.
- If no eligible role is available, report the blocker to the SM or user instead of bypassing Baton with a subagent.
- If the project enables Git workspace policy, run `workspace check` before registration and do not bypass a `strict` mismatch without an authorized, audited reason.
- For isolated Git worktrees, verify that every agent reports the same `baton project info` database path. Never initialize one Baton database per worktree.
- Keep mutable CR bodies in the shared Baton control root. Use `cr:<cr-id>` for CR-backed handoffs and `<commit-sha>:<path>` for immutable Git design documents.
- Build the dependency graph before registering handoffs.
- Treat work as parallel only after confirming that the jobs do not depend on the same unfinished decision and do not write the same files, schema, API contract, generated artifact, migration, or shared runtime state.
- When independence is uncertain, serialize the jobs. Register the upstream handoff first and add its ID to each downstream handoff with `--depends-on`.
- Use a named Gate when downstream work must be registered before a future predecessor ID exists or when release requires an explicit planning decision.
- Give each handoff one target role, a bounded objective, concrete exit criteria, and the source reference that defines its scope.
- Keep `role` for authorization and use optional `--workstream` for domain labels handled by that role’s single responsible agent. Prefer stable domain names such as `api-contract`, `ui-regression`, or `data-migration`; do not encode an agent name in the workstream.
- At a validation fan-in, register independent evidence-producing workstreams in parallel, then one final integration handoff that depends on every required result. The final merge, acceptance decision, and Gate release remain serialized.
- Do not create duplicate handoffs for the same output. Use `baton handoff list` and `baton handoff show` to inspect existing status and payload before replacing or retrying work.
- Do not use execution speed as evidence that jobs are independent.
- A predecessor marked `finished` does not prove that its commit exists in a downstream worktree or that its structured completion outcome passed. Handoff dependencies are after-completion edges. Before releasing success-dependent or integration-dependent work, inspect the outcome and effective commit, merge or cherry-pick the required commit into its base, and use an integration Gate for the acceptance decision.
- When planning requires a later reconciliation step, register a planning-role handoff that depends on every required worker handoff. If the final predecessor set is not known yet, keep that follow-up behind a named Gate until the plan is complete.
- A planning handoff belongs to the role queue, not to the agent instance that registered it. Write the objective, inputs, decisions, and exit criteria so the same responsible planning identity can safely resume it in a new runtime session without hidden conversation context.
- A planner or SM with direct design authority does not create and self-review a CR. Record the authoritative contract in the handoff or an immutable design reference, then register implementation work directly. Use a CR when another role proposes a change or independent/user review is required.
- Before registration, choose time-only, milestone-only, or hybrid execution. Time-only uses shifts without a milestone. Milestone-only uses the default milestone mode and renewable finite operational shifts. Hybrid uses an atomic global deadline created with the milestone. Do not infer milestone completion from an empty queue.
- When the project uses a milestone, create at most one open milestone, attach every required handoff with `register --milestone`, and keep all milestone execution inside the applicable finite shift.

## Planner And SM Operating Loop

Before waiting, inspect the applicable shift. Start the default `4h` role shift only when no active, stopped, or expired role/global scope exists. A planner or SM that both reviews CRs and receives handoffs uses the combined watcher:

```bash
baton watch --role planning --timeout 900
```

`watch` checks submitted CRs assigned to the role first, then ready handoffs. Use `cr list --status submitted --reviewer-role <role>` for an explicit queue audit. Exit `2` is only a bounded-loop timeout: check `shift status` and re-enter `watch` silently while the shift remains active. Use `watch --explain` when a timeout needs identity, workstream, or ownership diagnosis. After each CR decision or completed handoff, return to `watch` unless the push-first conditions below are satisfied. Exit `3`, shift expiry, an unrecoverable error, or explicit user direction ends the loop.

In polling mode, do not send a final response merely because the current planning action completed while the shift remains active; continuous circulation requires repeated bounded `watch` calls. In explicitly enabled Codex peer-notification mode, a planner may instead become addressable idle and end its current host turn when it owns no active handoff or claimed review, every expected return path is an explicit planning handoff, and every producer can notify the planner's active session. Addressable idle is not a Baton workflow status and has no waiter lease. On the next host message, re-read Baton with `watch`, `next`, or the referenced `handoff show` before claiming anything.

Retain `watch` for CR monitoring that has no notification path, unassigned planning-role work, stale or unavailable endpoints, failed delivery, and non-Codex hosts. A `sent` audit value means only host acceptance; inspect `notify status <job>` when claim acknowledgement is delayed. Never assume that host acceptance means the planner observed or claimed the handoff.

## Milestone Closure

Schema v16 grants `milestone.create` and `milestone.close` to `planning` and `sm`; schema v17 adds explicit `milestone` and `hybrid` execution modes. A project may explicitly grant either permission to another role, but planning authority must not be inferred from any custom role name. Create and link milestone-only work explicitly:

```bash
baton milestone create --title "M4 planned activities" --role planning
baton shift start --all
baton register ... --milestone MS-YYYY-MM-DD-001
```

For hybrid execution, create the milestone and global deadline atomically instead of running a separate initial `shift start --all`:

```bash
baton milestone create --title "M4 planned activities" --role planning \
  --mode hybrid --duration 4h
baton register ... --milestone MS-YYYY-MM-DD-001
```

Use `milestone status` or `milestone close <id> --check` as a read-only readiness diagnosis. Blockers include any linked handoff that is not finished, pending Gates, unresolved failure reviews, official implementation CRs not marked implemented, and blocking completion results whose full outcome-CR set is not implemented. `READY_FOR_PLANNER_CLOSE` means only that these mechanical blockers are clear. It is a prompt for the planner LLM to judge the registered plan, not an automatic completion or product-acceptance decision.

When readiness is reported, the planner LLM must:

1. Read `milestone show`, `milestone status`, every required handoff result, relevant CR decision, Gate evidence, and integrated commit reference.
2. Verify that every activity planned for this milestone was registered and completed. An empty queue does not prove that the plan was complete.
3. Distinguish planned-activity completion from product acceptance, release approval, and user validation. Those remain user decisions unless the project explicitly delegates them.
4. Close immediately when the planned scope is complete. Do not consume remaining shift time by inventing tests, cleanup, review, or improvements.
5. If required activity is missing, leave the milestone open, register that work explicitly, and extend or resume a shift only with the authority required by project policy.

Close only with explicit authority and evidence:

```bash
baton milestone close MS-YYYY-MM-DD-001 \
  --role planning \
  --evidence "All registered planned activities and required checks completed." \
  --end-shift all
```

The explicit `--end-shift all` boundary is mandatory and commits atomically with milestone completion. Report the result as "planned activities complete; user validation pending" when final acceptance has not occurred. In milestone-only mode, operational shift expiry pauses new work but does not retroactively invalidate completion evidence already established. In hybrid mode, the global deadline wins unless approved close commits first; ordinary close remains blocked until an authorized operator explicitly extends or restarts `all`. Never auto-extend, invent remaining work, or treat a cancelled required handoff as successful completion. If user validation later finds a defect, preserve the completed milestone history and create an explicit corrective CR, handoff, or later milestone.

## Opt-In Peer Dispatch Policy

- Use `handoff successors <finished-job>` for transport-neutral workflow inspection. It reports required roles and existing claimants; an `open` and `unassigned` successor is not assigned to the inspecting agent.
- Every reachable Codex task registers a stable agent profile, runtime thread ID, role, host, and model with `agent session-set`. Runtime metadata never grants permissions.
- `finish` immediately opens eligible direct dependents. After finishing a predecessor, use `notify targets <finished-job>` only to inspect opt-in Codex delivery candidates.
- For an open handoff with no real scheduling predecessor, use `notify candidates <ready-job>`; never add a false dependency only to create a messaging route.
- Send the Baton handoff ID to one existing candidate thread. Do not send the full job as an unaudited replacement contract and do not create a new thread.
- Record the actual host result with `notify record --status sent|failed`. Stored `sent` is displayed as `host_accepted` and does not prove observation or claim. Use `notify status <job> --stale-after <duration>` for derived liveness diagnosis. After failure, try another candidate or preserve the receiver's `wait`/`watch` fallback.
- A stale host-accepted result permits at most one same-recipient recovery while the handoff is open/unclaimed, the original session is active and idle, and the target shift is active. Send that follow-up first, then record it with `notify retry --notification <id> --reason stale_unclaimed --status sent|failed`. Failed recovery consumes the allowance; do not broadcast again.
- Audit recent delivery activity with `notify list --limit <count>`; newest-first is the default. Use exclusive ID cursors and `--recovery-only` when narrowing the audit, and explicit `--order oldest` only for chronological history. Do not replace Baton filtering with ad hoc database writes.
- When a host-accepted notification is externally verified to have ended in a terminal receiver-side failure, a role with `notification.observe` may append one `notify observe` record using only the fixed result and reason-class allowlists. Do not store raw host errors or treat this audit fact as a claim, lifecycle transition, or extra recovery allowance.
- Treat `outside_shift` as a delivery prohibition, not as a missing assignment. Leave the ready handoff `open`; the target role will discover it after its project-local shift resumes.
- Do not notify work that is blocked, cancelled, failed, or waiting on a Gate. The receiver must run `handoff show` and win `claim` before editing.
- One successful delivery record per handoff attempt is the duplicate-suppression boundary. Reviewed retry creates a new attempt; additional agents discover the same attempt through Baton rather than repeated broadcast messages.
- Keep a session active while its existing Codex task remains addressable by follow-up messages, even when it is not currently executing. End or replace stale endpoints explicitly.
- Do not require peer delivery from non-Codex hosts or other models. Their interoperable baseline is Baton state plus `next`, `wait`, `watch`, and `claim`.
- Candidate selection respects workstream registration and excludes agents that already own an active handoff or claimed CR review. Delivery still does not reserve capacity, so the receiver must claim before editing. At convergence points, register one fan-in handoff that depends on every required branch, optionally behind a Gate, so readiness and notification occur once after all inputs finish.
- A completed blocking result may link multiple CRs. Require the worker to repeat `finish --outcome-cr` for every known blocker. If another blocker is discovered later, use `handoff outcome-cr-link` under `handoff.evidence_correct`; do not rewrite the original completion or infer resolution until every linked CR is implemented.

## Parallel-Safety Decision

A handoff may be open in parallel only when all of the following are true:

1. It can finish without output from the other candidate handoffs.
2. Its write set does not overlap another candidate handoff's write set.
3. It does not change a contract that another candidate consumes.
4. Its test or migration setup does not mutate shared state used by another candidate.
5. Concurrent completion order cannot change the accepted result.

If any answer is false or unknown, express the required order with `--depends-on` or `--depends-on-gate`.

## Registration Examples

Independent work can be registered without dependency edges after the target roles declare
their non-overlapping write boundaries. For these examples, configure `src/frontend` and
`src/backend` for distinct responsible identities with `role boundary-set` first:

```bash
baton register \
  --title "Frontend copy update" \
  --role frontend \
  --write-path src/frontend \
  --source-ref "cr:CR-YYYY-MM-DD-example" \
  --objective "Update the approved frontend copy only." \
  --exit-criteria "The approved copy is rendered and verified."

baton register \
  --title "Backend retention cleanup" \
  --role backend \
  --write-path src/backend \
  --source-ref "cr:CR-YYYY-MM-DD-example" \
  --objective "Implement the approved retention cleanup without changing the frontend contract." \
  --exit-criteria "Retention behavior is covered by backend tests."
```

Sequential work must carry an explicit dependency:

```bash
baton register \
  --title "Implement API contract" \
  --role backend \
  --write-path src/backend \
  --source-ref "cr:CR-YYYY-MM-DD-example" \
  --objective "Implement the approved API contract." \
  --exit-criteria "The contract and backend tests pass."

baton register \
  --title "Integrate API client" \
  --role frontend \
  --write-path src/frontend \
  --depends-on HO-YYYY-MM-DD-001 \
  --source-ref "cr:CR-YYYY-MM-DD-example" \
  --objective "Integrate the completed API contract." \
  --exit-criteria "The client uses the completed contract and tests pass."
```

When the predecessor is not known yet, use a Gate rather than guessing an ID:

```bash
baton gate create api-contract-final --role planning

baton register \
  --title "Integrate final API contract" \
  --role frontend \
  --write-path src/frontend \
  --depends-on-gate api-contract-final \
  --source-ref "cr:CR-YYYY-MM-DD-example" \
  --objective "Integrate the planning-approved API contract." \
  --exit-criteria "The client matches the released contract."
```

Release the Gate only with evidence that the shared decision is final. Baton then promotes eligible blocked work transactionally.

## Failed Upstream Decisions

A failed handoff is not completed work. Its dependency descendants remain blocked while the automatically submitted failure CR is reviewed.

- Approve the failure CR only when retrying the original handoff is the chosen recovery. Then run `baton retry` and let the target role claim the reopened job.
- Reject the failure CR when the attempted approach must not be retried. Then use authorized `baton cancel` to cancel that failed job and its blocked dependency branch.
- Request a CR revision when the failure report lacks enough evidence to decide. Do not create a parallel replacement that leaves the original dependency unresolved.
- A standalone remediation handoff must cite the failed job in `--source-ref`; do not make it depend on that failed job. Use a scheduling dependency only when the remediation must wait for the original job to be retried and finished.
- `retry` increments the original handoff attempt. If peer notification is enabled, record the corrected-baseline delivery against that new attempt.
- Never use `promote-ready`, Gate release, or a replacement handoff to bypass a failed required dependency.

## Completed Validation Outcomes

A validation or analysis handoff may complete with `completion_outcome=fail|conditional|inconclusive` and `completion_blocking=1`. This differs from lifecycle `failed`: the assigned check completed, so ordinary handoff dependencies are satisfied.

- Inspect blocking completed results with `handoff list --status finished --blocking yes`, `status`, or `baton-report summary`.
- Treat the compatibility `outcome.blocking` count as a historical total. Use the RC7 open, implemented, terminal-unimplemented, and no-CR context counts plus `handoff show` before deciding whether action remains. Never infer risk acceptance from a rejected, cancelled, or superseded outcome CR.
- Put implementation that requires a passing result behind a named Gate. Release or cancel it only after reviewing `handoff show`, the effective commit evidence, and any `outcome_cr_id`.
- Do not change the finished row to hide a verdict. Register remediation or a new validation handoff with an explicit source reference.
- If commit evidence is wrong, append a reviewed correction with `handoff evidence-correct --reason ...`. `planning` and `sm` receive `handoff.evidence_correct` by default; the original claimant may also correct its own finished handoff under the target role.
- Treat an unresolved or `legacy_unchecked` commit as evidence requiring independent verification before integration. The unresolved override is for deliberate external or not-yet-fetched references, not ordinary typos.

## Approved Design Changes

Do not edit an approved CR body. Classify the impact and preserve unrelated work. Use an approved replacement CR when independent review is required; a planner/SM with direct design authority may instead reference its immutable authoritative design.

- Compatible or additive changes keep existing handoffs and add only the required work.
- Breaking changes use `cr supersede OLD_CR --by NEW_CR --role <admin-role> --reason <reason>`, or `--by-source-ref <immutable-ref>` when the acting planner/SM has direct design authority and no replacement review is required.
- Supersession immediately cancels linked `blocked` and `open` implementation handoffs and their blocked dependency descendants.
- A linked `in_progress` handoff becomes `cancel_requested`. Its claimant pauses before commit or integration while the reason is reviewed. If the work remains valid and its linked CR was not cancelled or superseded, use `cancel-withdraw --reason <review-result>` to preserve the original claim; otherwise direct the claimant to run `cancel-ack` with concrete evidence. Do not register replacement work that depends on an unacknowledged old result.
- Finished handoffs remain immutable audit evidence. Register explicit remediation handoffs under the replacement CR when their output must change.
- Use `cr create-handoff` for normal implementation assignment. If a general handoff with the exact `cr:<CR-ID>` source reference already finished before official linkage, the assigned reviewer may inspect and adopt it with `cr link-handoff`. Adoption requires a non-blocking result and verified effective commit evidence. The default candidate is only a mechanical hint for an approved CR with no official implementation; audit other exact-source records with `--include-related-handoffs`. Never create a synthetic no-change handoff merely to repair linkage, and never infer or backfill a link from titles or similar content.
- When one implementation route of the same approved CR was cancelled and replaced, record `cr supersede-handoff <cr> <cancelled-job> --replacement <new-job> --role <reviewer> --reason <reason>`. Do not mark the CR implemented until every replacement chain reaches a finished, non-blocking handoff.
- A failed linked implementation must complete its failure-CR decision before its parent CR can be cancelled or superseded.
- Use `cancel --force` only when the claimant cannot acknowledge cancellation. Record why cooperative cancellation was impossible.

While a potentially breaking CR is still under review, do not silently reinterpret existing handoffs. Use a Gate for work that was designed to await the decision. If immediate containment is required, explicitly stop the affected role and inspect every affected `open`, `blocked`, `in_progress`, and `cancel_requested` job before resuming it. Review the recorded cancellation reason before using `cancel-withdraw`; it cannot restore work whose implementation CR is already cancelled or superseded.

## Runtime Guarantees And Limits

Baton prevents two agents from successfully claiming the same handoff and keeps declared dependency transitions transactional. It does not inspect source files, predict write sets, detect semantic API conflicts, or infer missing dependency edges. The planner owns those decisions.

Baton permits one active claimed handoff or submitted CR review per concrete agent identity. This limits message pile-up, but it does not increase the throughput of a genuinely serial integration decision. Reduce that bottleneck by splitting independent evidence collection into distinct roles with separate write boundaries, keeping integration ownership explicit, and avoiding parallel writes to the same integration branch or shared environment.

Baton also cannot disable subagent or thread-creation tools provided by the agent host. The project `AGENTS.md` or equivalent host policy must enforce the no-subagent rule; this guide defines the required Baton behavior.

If a plan changes, use Baton cancellation and replacement handoffs with explicit user or SM authority. Do not edit SQLite directly and do not treat an agent's wait timeout as evidence that a dependency has completed.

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
