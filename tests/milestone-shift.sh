#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CLI="$ROOT/bin/baton"
REPORT="$ROOT/bin/baton-report"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/baton-milestone.XXXXXX")"
DB="$TMP/baton.sqlite3"
EXPIRY_DB="$TMP/expiry.sqlite3"
MIGRATION_DB="$TMP/migration.sqlite3"
MIGRATION16_DB="$TMP/migration-16.sqlite3"
CONCURRENT_DB="$TMP/concurrent.sqlite3"
BLOCKER_DB="$TMP/blockers.sqlite3"
HYBRID_EARLY_DB="$TMP/hybrid-early.sqlite3"
HYBRID_EXPIRY_DB="$TMP/hybrid-expiry.sqlite3"
trap 'rm -rf "$TMP"' EXIT

"$CLI" --db "$DB" init >/dev/null

if "$CLI" --db "$DB" milestone create \
  --title "Unauthorized milestone" --role backend >/dev/null 2>&1; then
  echo "ERROR: backend received milestone.create by default" >&2
  exit 1
fi
if "$CLI" --db "$DB" milestone create \
  --title "Invalid milestone duration" --role planning \
  --mode milestone --duration 4h >/dev/null 2>&1; then
  echo "ERROR: milestone-only mode accepted a hard deadline duration" >&2
  exit 1
fi
if "$CLI" --db "$DB" milestone create \
  --title "Missing hybrid duration" --role planning \
  --mode hybrid >/dev/null 2>&1; then
  echo "ERROR: hybrid mode accepted a missing duration" >&2
  exit 1
fi

MILESTONE="$("$CLI" --db "$DB" milestone create \
  --title "Bounded release slice" --role planning | awk '{print $3}')"
if "$CLI" --db "$DB" milestone create \
  --title "Second open milestone" --role sm >/dev/null 2>&1; then
  echo "ERROR: a second open milestone was accepted" >&2
  exit 1
fi

LINKED="$("$CLI" --db "$DB" register \
  --title "Milestone implementation" \
  --role backend \
  --milestone "$MILESTONE" \
  --objective "Implement the bounded release slice." \
  --exit-criteria "The result is verified." | awk '{print $1}')"
UNLINKED="$("$CLI" --db "$DB" register \
  --title "Legacy unlinked work" \
  --role backend \
  --objective "Preserve pre-milestone behavior." \
  --exit-criteria "The job can start without a shift." | awk '{print $1}')"

"$CLI" --db "$DB" handoff show "$LINKED" | grep "^milestone_id: $MILESTONE$" >/dev/null
"$CLI" --db "$DB" next --role backend | grep "^$UNLINKED" >/dev/null
if "$CLI" --db "$DB" claim "$LINKED" \
  --role backend --claimed-by backend-linked >/dev/null 2>&1; then
  echo "ERROR: milestone handoff was claimed without a finite shift" >&2
  exit 1
fi
"$CLI" --db "$DB" claim "$UNLINKED" \
  --role backend --claimed-by backend-linked >/dev/null
"$CLI" --db "$DB" finish "$UNLINKED" \
  --role backend \
  --evidence "Legacy compatibility verified." --outcome pass >/dev/null

"$CLI" --db "$DB" shift start --all --duration 4h >/dev/null
"$CLI" --db "$DB" next --role backend | grep "^$LINKED" >/dev/null
"$CLI" --db "$DB" claim "$LINKED" \
  --role backend --claimed-by backend-linked >/dev/null

if "$CLI" --db "$DB" milestone close "$MILESTONE" --check >/dev/null; then
  echo "ERROR: milestone close check ignored in-progress handoff" >&2
  exit 1
else
  test "$?" -eq 2
fi

"$CLI" --db "$DB" finish "$LINKED" \
  --role backend \
  --evidence "Milestone implementation verified." --outcome pass >/dev/null
"$CLI" --db "$DB" milestone status "$MILESTONE" \
  | grep "^READY_FOR_PLANNER_CLOSE $MILESTONE" >/dev/null
"$CLI" --db "$DB" milestone close "$MILESTONE" --check \
  | grep "^READY_FOR_PLANNER_CLOSE $MILESTONE" >/dev/null

if "$CLI" --db "$DB" milestone close "$MILESTONE" \
  --role backend --evidence "Not authorized." --end-shift all >/dev/null 2>&1; then
  echo "ERROR: backend received milestone.close by default" >&2
  exit 1
fi
if "$CLI" --db "$DB" milestone close "$MILESTONE" \
  --role sm --evidence "Missing explicit shift boundary." >/dev/null 2>&1; then
  echo "ERROR: milestone closed without --end-shift all" >&2
  exit 1
fi

"$CLI" --db "$DB" milestone close "$MILESTONE" \
  --role planning --evidence "All planned activities and checks completed." \
  --end-shift all | grep "stopped all shifts" >/dev/null
"$CLI" --db "$DB" milestone show "$MILESTONE" | grep "^COMPLETED $MILESTONE" >/dev/null
"$CLI" --db "$DB" control status | grep $'^all\tstopped' >/dev/null
"$REPORT" --db "$DB" summary --format json \
  | python3 -c 'import json,sys; assert json.load(sys.stdin)["milestones"] == [{"status": "completed", "count": 1}]'
"$REPORT" --db "$DB" audit --milestone "$MILESTONE" \
  | grep $'milestone\t'"$MILESTONE"$'\tcompleted\t' >/dev/null

EMPTY_MILESTONE="$("$CLI" --db "$DB" milestone create \
  --title "Empty queue is not completion" --role sm | awk '{print $3}')"
set +e
EMPTY_OUTPUT="$("$CLI" --db "$DB" milestone close "$EMPTY_MILESTONE" --check)"
EMPTY_STATUS=$?
set -e
test "$EMPTY_STATUS" -eq 2
grep 'no_required_handoffs' <<<"$EMPTY_OUTPUT" >/dev/null

"$CLI" --db "$EXPIRY_DB" init >/dev/null
EXPIRY_MILESTONE="$("$CLI" --db "$EXPIRY_DB" milestone create \
  --title "Expired shift" --role sm | awk '{print $3}')"
EXPIRY_JOB="$("$CLI" --db "$EXPIRY_DB" register \
  --title "Must not start late" --role backend --milestone "$EXPIRY_MILESTONE" \
  --objective "Respect the finite shift." --exit-criteria "Late claims are rejected." \
  | awk '{print $1}')"
"$CLI" --db "$EXPIRY_DB" shift start --all --duration 1 >/dev/null
sleep 2
if "$CLI" --db "$EXPIRY_DB" next --role backend >/dev/null; then
  echo "ERROR: expired milestone handoff remained ready" >&2
  exit 1
fi
if "$CLI" --db "$EXPIRY_DB" claim "$EXPIRY_JOB" \
  --role backend --claimed-by backend-late >/dev/null 2>&1; then
  echo "ERROR: expired milestone handoff was claimed" >&2
  exit 1
fi
"$CLI" --db "$EXPIRY_DB" milestone show "$EXPIRY_MILESTONE" \
  | grep "status=open" >/dev/null

"$CLI" --db "$CONCURRENT_DB" init >/dev/null
CONCURRENT_MILESTONE="$("$CLI" --db "$CONCURRENT_DB" milestone create \
  --title "Concurrent close" --role sm | awk '{print $3}')"
CONCURRENT_JOB="$("$CLI" --db "$CONCURRENT_DB" register \
  --title "Ready once" --role qa --milestone "$CONCURRENT_MILESTONE" \
  --objective "Provide one closure candidate." --exit-criteria "Completion is recorded." \
  | awk '{print $1}')"
"$CLI" --db "$CONCURRENT_DB" shift start --all >/dev/null
"$CLI" --db "$CONCURRENT_DB" claim "$CONCURRENT_JOB" \
  --role qa --claimed-by qa-concurrent >/dev/null
"$CLI" --db "$CONCURRENT_DB" finish "$CONCURRENT_JOB" \
  --role qa --evidence "Concurrent close fixture complete." --outcome pass >/dev/null
set +e
"$CLI" --db "$CONCURRENT_DB" milestone close "$CONCURRENT_MILESTONE" \
  --role sm --evidence "Closer one." --end-shift all >"$TMP/close-one" 2>&1 &
CLOSE_ONE_PID=$!
"$CLI" --db "$CONCURRENT_DB" milestone close "$CONCURRENT_MILESTONE" \
  --role sm --evidence "Closer two." --end-shift all >"$TMP/close-two" 2>&1 &
CLOSE_TWO_PID=$!
wait "$CLOSE_ONE_PID"
CLOSE_ONE_STATUS=$?
wait "$CLOSE_TWO_PID"
CLOSE_TWO_STATUS=$?
set -e
test "$((CLOSE_ONE_STATUS + CLOSE_TWO_STATUS))" -eq 2
python3 - "$CONCURRENT_DB" <<'PY'
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as con:
    completed = con.execute(
        "select count(*) from milestone_events where event_type = 'completed'"
    ).fetchone()[0]
    stopped = con.execute(
        "select stopped from handoff_controls where scope = 'all'"
    ).fetchone()[0]
if completed != 1 or stopped != 1:
    raise SystemExit(f"non-atomic concurrent close: completed={completed} stopped={stopped}")
PY

"$CLI" --db "$BLOCKER_DB" init >/dev/null
BLOCKER_MILESTONE="$("$CLI" --db "$BLOCKER_DB" milestone create \
  --title "Closure blockers" --role sm | awk '{print $3}')"
"$CLI" --db "$BLOCKER_DB" shift start --all >/dev/null
"$CLI" --db "$BLOCKER_DB" gate create milestone-gate --role planning >/dev/null
"$CLI" --db "$BLOCKER_DB" register \
  --title "Pending gated work" --role qa --milestone "$BLOCKER_MILESTONE" \
  --depends-on-gate milestone-gate \
  --objective "Remain behind the Gate." --exit-criteria "The Gate is released." >/dev/null
BLOCKER_CR="$("$CLI" --db "$BLOCKER_DB" cr create \
  --title "Blocking milestone outcome" --author-role backend \
  --reviewer-role planning --dir "$TMP/blocker-cr" | awk '{print $1}')"
BLOCKING_JOB="$("$CLI" --db "$BLOCKER_DB" register \
  --title "Completed blocking validation" --role backend \
  --milestone "$BLOCKER_MILESTONE" \
  --objective "Record the blocking result." --exit-criteria "The result and CR are linked." \
  | awk '{print $1}')"
"$CLI" --db "$BLOCKER_DB" claim "$BLOCKING_JOB" \
  --role backend --claimed-by backend-blocker >/dev/null
"$CLI" --db "$BLOCKER_DB" finish "$BLOCKING_JOB" \
  --role backend --evidence "Blocking result recorded." \
  --outcome fail --blocking --outcome-cr "$BLOCKER_CR" >/dev/null
set +e
BLOCKER_OUTPUT="$("$CLI" --db "$BLOCKER_DB" milestone close \
  "$BLOCKER_MILESTONE" --check)"
BLOCKER_STATUS=$?
set -e
test "$BLOCKER_STATUS" -eq 2
grep 'gate_not_released' <<<"$BLOCKER_OUTPUT" >/dev/null
grep 'blocking_outcome_unresolved' <<<"$BLOCKER_OUTPUT" >/dev/null

"$CLI" --db "$HYBRID_EARLY_DB" init >/dev/null
HYBRID_EARLY_MILESTONE="$("$CLI" --db "$HYBRID_EARLY_DB" milestone create \
  --title "Hybrid early completion" --role planning --mode hybrid --duration 1m \
  | awk '{print $3}')"
"$CLI" --db "$HYBRID_EARLY_DB" milestone show "$HYBRID_EARLY_MILESTONE" \
  | grep "mode=hybrid" >/dev/null
"$CLI" --db "$HYBRID_EARLY_DB" shift status \
  | grep '^all' | grep 'active' >/dev/null
HYBRID_EARLY_JOB="$("$CLI" --db "$HYBRID_EARLY_DB" register \
  --title "Finish hybrid early" --role backend --milestone "$HYBRID_EARLY_MILESTONE" \
  --objective "Complete before the deadline." --exit-criteria "Completion is recorded." \
  | awk '{print $1}')"
"$CLI" --db "$HYBRID_EARLY_DB" claim "$HYBRID_EARLY_JOB" \
  --role backend --claimed-by hybrid-early >/dev/null
"$CLI" --db "$HYBRID_EARLY_DB" finish "$HYBRID_EARLY_JOB" \
  --role backend --evidence "Completed before the deadline." --outcome pass >/dev/null
"$CLI" --db "$HYBRID_EARLY_DB" milestone close "$HYBRID_EARLY_MILESTONE" \
  --role planning --evidence "Planned activity completed early." --end-shift all >/dev/null
"$CLI" --db "$HYBRID_EARLY_DB" control status | grep $'^all\tstopped' >/dev/null

"$CLI" --db "$HYBRID_EXPIRY_DB" init >/dev/null
HYBRID_EXPIRY_MILESTONE="$("$CLI" --db "$HYBRID_EXPIRY_DB" milestone create \
  --title "Hybrid deadline first" --role planning --mode hybrid --duration 1s \
  | awk '{print $3}')"
HYBRID_EXPIRY_JOB="$("$CLI" --db "$HYBRID_EXPIRY_DB" register \
  --title "Report after hybrid deadline" --role backend \
  --milestone "$HYBRID_EXPIRY_MILESTONE" \
  --objective "Preserve a late completion report." \
  --exit-criteria "The report is stored without closing the milestone." \
  | awk '{print $1}')"
"$CLI" --db "$HYBRID_EXPIRY_DB" claim "$HYBRID_EXPIRY_JOB" \
  --role backend --claimed-by hybrid-late >/dev/null
sleep 2
"$CLI" --db "$HYBRID_EXPIRY_DB" finish "$HYBRID_EXPIRY_JOB" \
  --role backend --evidence "Late report preserved." --outcome pass >/dev/null
set +e
HYBRID_EXPIRY_OUTPUT="$("$CLI" --db "$HYBRID_EXPIRY_DB" milestone close \
  "$HYBRID_EXPIRY_MILESTONE" --check)"
HYBRID_EXPIRY_STATUS=$?
set -e
test "$HYBRID_EXPIRY_STATUS" -eq 2
grep 'hybrid_global_shift_inactive' <<<"$HYBRID_EXPIRY_OUTPUT" >/dev/null
if "$CLI" --db "$HYBRID_EXPIRY_DB" milestone close "$HYBRID_EXPIRY_MILESTONE" \
  --role planning --evidence "Must not close after deadline." \
  --end-shift all >/dev/null 2>&1; then
  echo "ERROR: hybrid milestone closed after its global deadline" >&2
  exit 1
fi
"$CLI" --db "$HYBRID_EXPIRY_DB" shift status \
  | grep '^all' | grep 'expired' >/dev/null
"$CLI" --db "$HYBRID_EXPIRY_DB" milestone show "$HYBRID_EXPIRY_MILESTONE" \
  | grep 'status=open' >/dev/null
"$CLI" --db "$HYBRID_EXPIRY_DB" shift extend --all --duration 1m >/dev/null
"$CLI" --db "$HYBRID_EXPIRY_DB" milestone close "$HYBRID_EXPIRY_MILESTONE" \
  --role planning --evidence "Explicit extension permitted reassessment." \
  --end-shift all >/dev/null

"$CLI" --db "$MIGRATION_DB" init >/dev/null
"$CLI" --db "$MIGRATION_DB" role add release-manager >/dev/null
"$CLI" --db "$MIGRATION_DB" role permission-add \
  release-manager handoff.register >/dev/null
python3 - "$MIGRATION_DB" <<'PY'
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as con:
    con.execute("delete from role_permissions where permission like 'milestone.%'")
    con.execute("drop table milestone_events")
    con.execute("drop table milestone_handoffs")
    con.execute("drop table milestones")
    if "dispatch_receipt_id" in {row[1] for row in con.execute("pragma table_info(handoff_notifications)")}:
        con.execute("alter table handoff_notifications drop column dispatch_receipt_id")
    con.execute("drop table if exists dispatch_events")
    con.execute("drop table if exists dispatch_scopes")
    con.execute("drop table if exists dispatch_receipts")
    con.execute("drop table if exists handoff_cr_body_grants")
    con.execute("drop table if exists role_executions")
    con.execute("drop table if exists role_boundaries")
    con.execute("drop table if exists handoff_write_paths")
    con.execute("delete from schema_migrations where version in (17, 18, 19, 20)")
    if "dispatch_receipt_id" in {row[1] for row in con.execute("pragma table_info(handoff_notifications)")}:
        con.execute("alter table handoff_notifications drop column dispatch_receipt_id")
    con.execute("drop table if exists dispatch_events")
    con.execute("drop table if exists dispatch_scopes")
    con.execute("drop table if exists dispatch_receipts")
    con.execute("drop table if exists handoff_cr_body_grants")
    con.execute("drop table if exists role_executions")
    con.execute("drop table if exists role_boundaries")
    con.execute("drop table if exists handoff_write_paths")
    con.execute("delete from schema_migrations where version = 16")
PY
"$CLI" --db "$MIGRATION_DB" migrate \
  | grep 'schema=15->20 applied=16:milestone_shift_boundaries,17:execution_boundary_modes,18:single_agent_role_boundaries,19:delegation_safety_contracts,20:durable_dispatch_receipts' >/dev/null
"$CLI" --db "$MIGRATION_DB" role permission-list sm \
  | grep $'^sm\tmilestone.create$' >/dev/null
"$CLI" --db "$MIGRATION_DB" role permission-list sm \
  | grep $'^sm\tmilestone.close$' >/dev/null
"$CLI" --db "$MIGRATION_DB" role permission-list planning \
  | grep $'^planning\tmilestone.create$' >/dev/null
"$CLI" --db "$MIGRATION_DB" role permission-list planning \
  | grep $'^planning\tmilestone.close$' >/dev/null
"$CLI" --db "$MIGRATION_DB" role permission-list release-manager \
  | grep $'^release-manager\thandoff.register$' >/dev/null
"$CLI" --db "$MIGRATION_DB" migrate --check | grep 'schema=20' >/dev/null

PYTHONPATH="$ROOT/src" python3 - "$MIGRATION16_DB" <<'PY'
import sqlite3
import sys

from agents_baton import cli

cli.MIGRATIONS = tuple(item for item in cli.MIGRATIONS if item[0] <= 16)
cli.LATEST_SCHEMA_VERSION = 16
with sqlite3.connect(sys.argv[1]) as con:
    con.row_factory = sqlite3.Row
    cli.migrate_schema(con)
    created_at = cli.utc_now()
    con.execute(
        """
        insert into milestones(milestone_id, title, status, created_by_role, created_at)
        values ('MS-LEGACY-001', 'Schema 16 milestone', 'open', 'planning', ?)
        """,
        (created_at,),
    )
    cli.set_shift_until(con, "all", "2099-01-01 00:00:00.000000 UTC", "legacy shift")
    con.commit()
PY
"$CLI" --db "$MIGRATION16_DB" migrate \
  | grep 'schema=16->20 applied=17:execution_boundary_modes,18:single_agent_role_boundaries,19:delegation_safety_contracts,20:durable_dispatch_receipts' >/dev/null
"$CLI" --db "$MIGRATION16_DB" milestone show MS-LEGACY-001 \
  | grep 'mode=milestone' >/dev/null
"$CLI" --db "$MIGRATION16_DB" shift status | grep '^all' | grep 'active' >/dev/null

echo "OK execution modes, milestone boundaries, finite shifts, closure audit, and schema migration"
