# Host-assisted Dispatch Receipts

Available in unreleased `0.7.0.dev5` / schema 20. Baton records dispatch intent/results; it **never sends an
App message, starts an agent, or grants host authorization**. See `baton help dispatch`.

## Preconditions

Default is off. Configure one job/attempt's local Codex recipient identity, endpoint and generation explicitly.
The sender needs `handoff.register`, a registered identity/endpoint, an active reservation and matching token.
The receiver needs its own identity/endpoint and active reservation. Prepare/begin require open work, current
CR/write contracts, idle workload, finished dependencies/released Gates, and finite shifts for sender and target.
Prepared/sending/unknown receipts pin receiver capacity to that handoff. Host-accepted but still open/unclaimed
work stays pinned until claimed or made terminal. Other handoff/CR claims and peer wake-ups are deferred;
next/watch select the allocated handoff instead of repeatedly offering an unclaimable review. This applies only to opt-in dispatch.
`--approval-ref` is an audit label, not a credential. `--host-state` is a caller observation, not an App lookup.
Actual messaging still requires direct human authorization accepted by the host.

## Workflow

Use the same explicit authority DB for both peers. These commands only perform bookkeeping:

```bash
baton --db "$DB" --execution-token "$SENDER_TOKEN" dispatch configure "$JOB" \
  --role planning --agent-id "$SENDER" --to-agent "$RECEIVER" \
  --thread-id "$LOCAL_THREAD" --approval-ref "direct-user-approved-trial"
baton --db "$DB" --execution-token "$SENDER_TOKEN" dispatch prepare "$JOB" \
  --role planning --agent-id "$SENDER" --host-state idle --approval-ref "direct-user-approved-trial"
baton --db "$DB" --execution-token "$SENDER_TOKEN" dispatch begin "$RECEIPT" \
  --role planning --agent-id "$SENDER" --host-state idle --approval-ref "direct-user-approved-trial"
```

Read receipt_id from prepare's JSON. Prepare always returns `host_call_allowed: false`; repeated prepare returns
the existing receipt with `created: false`, never a resend instruction. Begin consumes prepared state once.
Only after successful begin, fresh App endpoint/idle checks and real human authorization may the caller send one
wake-up hint. A failed begin means no host call. `authority_db` in the envelope is a local routing locator,
not project identity. Never put either role's execution token in the prompt, envelope, references or audit.

Record the actual host result, then inspect the receipt:

```bash
baton --db "$DB" --execution-token "$SENDER_TOKEN" dispatch record "$RECEIPT" \
  --role planning --agent-id "$SENDER" --result host_accepted --message-ref "$HOST_MESSAGE_ID"
baton --db "$DB" dispatch status "$RECEIPT"
```

Accepted results project transactionally to one legacy sent notification, displayed as host_accepted. They prove
neither observation nor claim/completion. The receiver reads the contract and uses its own token to claim/report.
Status reports completion_reported mechanically; evidence_accepted stays false. Validation, Gate/CR decisions,
milestone closure, release approval and subsequent work remain explicit authorized actions.

## Failure And Recovery

States: `prepared -> sending -> host_accepted|rejected|unknown`. No automatic retransmission is provided.
Prepared can be rejected with a reason after confirming no send occurred. Timeout/ACK loss means record unknown
with a non-secret reason; do not guess from a timer or thread final/idle. Crash after begin can leave sending.
Check the host and DB, then record the known result or unknown. Resolve unknown with record --reconcile and a
reason. Identical result/reference/reason is idempotent; final results cannot be overwritten. Reconciliation never resends.

Disable future begin with configure --disable --reason using sender credentials. Disabling does not finalize a
receipt. Reconcile prepared/sending/unknown before releasing/replacing either role's execution, changing its
boundary, or upgrading/moving the DB. Preserve tokens for late bookkeeping: stop/deadline does not block existing
receipt results or already-claimed completion reports. Lost tokens/process stop require operator review, not takeover.

Never also send through ordinary notify record/retry for a dispatch-owned attempt. Those writes are rejected;
candidates display dispatch_prepared/sending/unknown/rejected or already_notified. Existing successful legacy
notifications block new prepare. Rejected/uncertain dispatch uses normal wait/watch fallback, not a broadcast.

## Upgrade And Limits

Stop/drain with the old compatible executable before replacement. Preflight displays unresolved receipts without
tokens; migration/apply requires receipt and execution/workflow drain. Migration 20 adds empty dispatch tables and
a nullable legacy link without deleting workflow/identity/audit. Incompatible table-name collisions are refused.
Read the upgrade, changelog and dispatch guides and review project AGENTS.md before resuming.

This is same-authority cooperative bookkeeping, not OS isolation, remote authentication, independent-DB fencing
or exactly-once physical delivery. App busy/interrupt behavior, trusted approval provenance, token lifecycle and
real cross-thread delivery still need a separately approved trial. No server, scheduler, new-thread creator or gateway is installed.
