#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CLI="$ROOT/bin/baton"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/baton-help.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

"$CLI" -h >"$TMP/root-short.txt"
"$CLI" --help >"$TMP/root-long.txt"
"$CLI" help >"$TMP/root-command.txt"
cmp "$TMP/root-short.txt" "$TMP/root-long.txt"
cmp "$TMP/root-short.txt" "$TMP/root-command.txt"
grep 'help.*show command help' "$TMP/root-command.txt" >/dev/null
grep "baton guide list" "$TMP/root-command.txt" >/dev/null
grep "baton guide show" "$TMP/root-command.txt" >/dev/null
grep "baton-report audit|summary" "$TMP/root-command.txt" >/dev/null
grep "bootstrap|worker|planner" "$TMP/root-command.txt" >/dev/null
grep -- '--workspace-root WORKSPACE_ROOT' "$TMP/root-command.txt" >/dev/null
grep 'BATON_DB' "$TMP/root-command.txt" >/dev/null

"$CLI" project migrate -h >"$TMP/migrate-short.txt"
"$CLI" help project migrate >"$TMP/migrate-command.txt"
cmp "$TMP/migrate-short.txt" "$TMP/migrate-command.txt"
grep -- '--source-db SOURCE_DB' "$TMP/migrate-command.txt" >/dev/null
grep -- '--plan-token PLAN_TOKEN' "$TMP/migrate-command.txt" >/dev/null
"$CLI" help upgrade preflight | grep 'global maintenance stop' >/dev/null

"$CLI" help guide show | grep '{bootstrap,worker,planner,git,upgrade,changelog,dispatch}' >/dev/null
"$CLI" help workspace check | grep -- '--job JOB_ID' >/dev/null
"$CLI" help workspace events | grep -- '--limit LIMIT' >/dev/null
"$CLI" help handoff successors | grep 'without assigning work' >/dev/null
"$CLI" help register | grep -- '--milestone MILESTONE' >/dev/null
"$CLI" help milestone create | grep -- '--mode {milestone,hybrid}' >/dev/null
"$CLI" help milestone create | grep -- '--duration DURATION' >/dev/null
"$CLI" help milestone close | grep -- '--end-shift {all}' >/dev/null
"$CLI" help milestone close | grep -- '--check' >/dev/null
"$CLI" help agent session-set | grep -- '--thread-id THREAD_ID' >/dev/null
"$CLI" help agent session-set | grep -- '--model MODEL' >/dev/null
"$CLI" help agent session-end | grep -- '--reason REASON' >/dev/null
"$CLI" help agent session-list | grep -- '--status {active,inactive}' >/dev/null
"$CLI" help fail | grep -- '--reviewer-role REVIEWER_ROLE' >/dev/null
"$CLI" help retry | grep -- '--cr-id CR_ID' >/dev/null
"$CLI" help cancel | grep -- '--force' >/dev/null
"$CLI" help cancel-ack | grep -- '--evidence EVIDENCE' >/dev/null
"$CLI" help cancel-withdraw | grep -- '--reason REASON' >/dev/null
"$CLI" help notify targets | grep -- '--from-agent FROM_AGENT' >/dev/null
"$CLI" help notify targets | grep 'outside_shift' >/dev/null
"$CLI" help notify candidates | grep 'without requiring a' >/dev/null
"$CLI" help notify candidates | grep 'predecessor edge' >/dev/null
"$CLI" help notify record | grep -- '--status {sent,failed}' >/dev/null
"$CLI" help notify retry | grep -- '--notification NOTIFICATION' >/dev/null
"$CLI" help notify retry | grep -- '--stale-after STALE_AFTER' >/dev/null
"$CLI" help notify list | grep -- '--job JOB_ID' >/dev/null
"$CLI" help notify list | grep -- '--order {oldest,newest}' >/dev/null
"$CLI" help notify list | grep 'default: newest' >/dev/null
"$CLI" help notify list | grep -- '--limit LIMIT' >/dev/null
"$CLI" help notify list | grep -- '--after-id AFTER_ID' >/dev/null
"$CLI" help notify list | grep -- '--before-id BEFORE_ID' >/dev/null
"$CLI" help notify list | grep -- '--recovery-only' >/dev/null
"$CLI" help notify status | grep -- '--stale-after STALE_AFTER' >/dev/null
"$CLI" help watch | grep 'CR review first' >/dev/null
"$CLI" help watch | grep -- '--explain' >/dev/null
"$CLI" help wait | grep -- '--explain' >/dev/null
"$CLI" help next | grep -- '--explain' >/dev/null
"$CLI" help cr list | grep -- '--body-integrity' >/dev/null
"$CLI" help cr list | grep 'active submitted-review claimant' >/dev/null
"$CLI" help finish | grep -- '--outcome' >/dev/null
"$CLI" help finish | grep -- '--allow-unresolved-commit' >/dev/null
"$CLI" help handoff list | grep -- '--blocking' >/dev/null
"$CLI" help handoff evidence-correct | grep -- '--commit COMMIT' >/dev/null
"$CLI" help cr show | grep 'CR_ID' >/dev/null
"$CLI" help cr show | grep -- '--include-related-handoffs' >/dev/null
"$CLI" help cr status | grep -- '--include-related-handoffs' >/dev/null
"$CLI" help cr seal | grep -- '--evidence EVIDENCE' >/dev/null
"$CLI" help cr supersede | grep -- '--by NEW_CR_ID' >/dev/null
"$CLI" help cr supersede | grep -- '--by-source-ref SOURCE_REF' >/dev/null
"$CLI" help cr supersede-handoff | grep -- '--replacement REPLACEMENT_JOB_ID' >/dev/null
"$CLI" help cr link-handoff | grep -- '--reason REASON' >/dev/null
if "$CLI" help unknown-command >/dev/null 2>&1; then
  echo "ERROR: help accepted an unknown command" >&2
  exit 1
fi

echo "OK command help"

"$CLI" help role boundary-set | grep -- '--write-path' >/dev/null
"$CLI" help handoff declare-writes | grep -- '--cr-body' >/dev/null
"$CLI" help handoff declare-writes | grep -- '--read-only' >/dev/null
"$CLI" help cr seal | grep -- '--claimed-by' >/dev/null
"$CLI" help cr resubmit | grep -- '--claimed-by' >/dev/null
"$CLI" help agent execution-acquire | grep -- '--device-id' >/dev/null
"$CLI" help cr create-handoff | grep -- '--write-path' >/dev/null
"$CLI" help | grep -- '--execution-token' >/dev/null
"$CLI" help dispatch begin | grep -- '--host-state' >/dev/null
"$CLI" help dispatch record | grep -- '--reconcile' >/dev/null
