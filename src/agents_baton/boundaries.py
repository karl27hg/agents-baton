"""Project-local role ownership and cooperative execution reservations.

These checks protect Baton transitions, not OS processes or filesystem writes.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
import unicodedata
from agents_baton import dispatch
from datetime import datetime, timezone
from pathlib import PurePosixPath

_execution_token = ""


def set_execution_token(value: str) -> None:
    global _execution_token
    _execution_token = value.strip()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def legacy_bindings(con: sqlite3.Connection) -> dict[str, set[str]]:
    bindings: dict[str, set[str]] = {}
    queries = (
        "select role_id, agent_id from agent_workstreams",
        "select role_id, agent_id from agent_sessions where status='active'",
        "select target_role, claimed_by from handoff_jobs where status in ('in_progress','cancel_requested')",
        "select reviewer_role, review_claimed_by from change_requests where status='submitted'",
    )
    for query in queries:
        for role, agent in con.execute(query):
            if agent:
                bindings.setdefault(role, set()).add(agent)
    return bindings


def migration(con: sqlite3.Connection) -> None:
    bindings = legacy_bindings(con)
    conflicts = [f"{role}={','.join(sorted(agents))}" for role, agents in bindings.items() if len(agents) > 1]
    inverse: dict[str, set[str]] = {}
    for role, agents in bindings.items():
        for agent in agents:
            inverse.setdefault(agent, set()).add(role)
    conflicts += [f"agent {agent} roles={','.join(sorted(roles))}" for agent, roles in inverse.items() if len(roles) > 1]
    if conflicts:
        # Raised inside migration transaction: no historical record is deleted or merged.
        raise ValueError("role boundary conflict; review with previous Baton before migration: " + "; ".join(sorted(conflicts)))
    for statement in (
        """create table if not exists role_boundaries (
            role_id text primary key references roles(role_id),
            agent_id text not null unique,
            scope text not null default '',
            write_paths text not null default '[]',
            created_at text not null, updated_at text not null
        )""",
        """create table if not exists role_executions (
            role_id text primary key references role_boundaries(role_id),
            generation integer not null default 0,
            token text unique, device_id text, session_id text, process_id text,
            acquired_at text, released_at text
        )""",
        """create table if not exists handoff_write_paths (
            job_id text primary key references handoff_jobs(job_id),
            write_paths text not null
        )""",
    ):
        con.execute(statement)
    # Unambiguous live identities are preserved; historical endpoints/claims remain untouched.
    for role, agents in bindings.items():
        agent = next(iter(agents))
        con.execute("insert or ignore into role_boundaries(role_id,agent_id,created_at,updated_at) values (?,?,?,?)", (role, agent, now(), now()))


def check_execution(con: sqlite3.Connection, role: str) -> None:
    slot = con.execute("select token from role_executions where role_id=?", (role,)).fetchone()
    active = slot and slot['token']
    if active and active != _execution_token:
        raise SystemExit(f"ERROR: role {role} has an active execution reservation; matching --execution-token is required")
    if _execution_token and not active:
        raise SystemExit(f"ERROR: stale execution token for role {role}")


def require_owner(con: sqlite3.Connection, role: str, agent: str, *, execution: bool = True) -> None:
    owner = con.execute("select agent_id from role_boundaries where role_id=?", (role,)).fetchone()
    if owner and owner['agent_id'] != agent:
        raise SystemExit(f"ERROR: role {role} is bound to agent {owner['agent_id']}, not {agent}")
    other = con.execute("select role_id from role_boundaries where agent_id=? and role_id!=?", (agent, role)).fetchone()
    if other:
        raise SystemExit(f"ERROR: agent {agent} is already responsible for role {other['role_id']}")
    if not owner:
        stamp = now()
        con.execute("insert into role_boundaries(role_id,agent_id,created_at,updated_at) values (?,?,?,?)", (role, agent, stamp, stamp))
    if execution:
        check_execution(con, role)


def owner_agent(con: sqlite3.Connection, role: str) -> str:
    row = con.execute("select agent_id from role_boundaries where role_id=?", (role,)).fetchone()
    return str(row['agent_id']) if row else role


def eligible(con: sqlite3.Connection, role: str, agent: str) -> bool:
    owner = con.execute("select agent_id from role_boundaries where role_id=?", (role,)).fetchone()
    if not owner:
        return not con.execute("select 1 from role_boundaries where agent_id=? and role_id!=?", (agent,role)).fetchone()
    return not agent or owner['agent_id'] == agent


def normalize_paths(values: list[str]) -> list[str]:
    result = []
    for raw in values:
        value = unicodedata.normalize('NFC', raw.strip())
        parts = value.split('/')
        if not value or value.startswith('/') or '\\' in value or any(p in ('', '.', '..') for p in parts) or any(c in value for c in '*?[]'):
            raise SystemExit(f"ERROR: write path must be a literal relative path without traversal or globs: {raw}")
        if parts[0].casefold() in {'.git', '.baton', '.agents', '.codex', '.aws'}:
            raise SystemExit(f"ERROR: protected control path cannot be delegated: {raw}")
        result.append(str(PurePosixPath(value)))
    return sorted(set(result))


def covers(parent: str, child: str) -> bool:
    parent = unicodedata.normalize('NFC', parent).casefold()
    child = unicodedata.normalize('NFC', child).casefold()
    return child == parent or child.startswith(parent + '/')


def validate_writes(con: sqlite3.Connection, role: str, paths: list[str]) -> list[str]:
    paths = normalize_paths(paths)
    row = con.execute("select write_paths from role_boundaries where role_id=?", (role,)).fetchone()
    permitted = json.loads(row['write_paths']) if row else []
    for path in paths:
        if not any(covers(prefix, path) for prefix in permitted):
            raise SystemExit(f"ERROR: write path {path} is outside role {role}'s declared boundary")
    return paths


def validate_handoff(con: sqlite3.Connection, role: str, job: str) -> None:
    row = con.execute("select write_paths from handoff_write_paths where job_id=?", (job,)).fetchone()
    if not row:
        raise SystemExit(f"ERROR: legacy handoff {job} has no write declaration; use 'baton handoff declare-writes' before a new claim")
    validate_writes(con, role, json.loads(row['write_paths']))
    grant = con.execute("select cr_id from handoff_cr_body_grants where job_id=?", (job,)).fetchone()
    if grant:
        cr = con.execute("select * from change_requests where cr_id=?", (grant['cr_id'],)).fetchone()
        linked = con.execute("select 1 from cr_handoffs where job_id=? and cr_id=? and kind='revision'", (job, grant['cr_id'])).fetchone()
        if not cr or not linked or cr['author_role'] != role or cr['status'] != 'revision_requested' or cr['active_revision_job_id'] != job:
            raise SystemExit(f"ERROR: CR body grant is no longer active for handoff {job}")


def configure(con: sqlite3.Connection, role: str, agent: str, scope: str, values: list[str]) -> None:
    require_owner(con, role, agent, execution=False)
    dispatch.require_role_drained(con, role)
    busy = con.execute("select 1 from role_executions where role_id=? and token is not null", (role,)).fetchone()
    busy = busy or con.execute("select 1 from handoff_jobs where target_role=? and status in ('in_progress','cancel_requested')", (role,)).fetchone()
    busy = busy or con.execute("select 1 from change_requests where reviewer_role=? and status='submitted' and review_claimed_by is not null", (role,)).fetchone()
    if busy:
        raise SystemExit(f"ERROR: drain role {role} before changing its boundary")
    paths = normalize_paths(values)
    for row in con.execute("select role_id,write_paths from role_boundaries where role_id!=?", (role,)):
        for other in json.loads(row['write_paths']):
            for path in paths:
                if covers(path, other) or covers(other, path):
                    raise SystemExit(f"ERROR: write boundary {path} overlaps role {row['role_id']} path {other}")
    if not scope.strip():
        raise SystemExit("ERROR: --scope cannot be blank")
    con.execute("update role_boundaries set scope=?,write_paths=?,updated_at=? where role_id=?", (scope.strip(), json.dumps(paths), now(), role))


def acquire(con: sqlite3.Connection, role: str, agent: str, device: str, session: str, process: str) -> tuple[str, int]:
    require_owner(con, role, agent, execution=False)
    dispatch.require_role_drained(con, role)
    if not all(v.strip() for v in (device, session, process)):
        raise SystemExit("ERROR: device, session, and process identifiers cannot be blank")
    previous = con.execute("select * from role_executions where role_id=?", (role,)).fetchone()
    if previous and previous['token']:
        raise SystemExit(f"ERROR: role {role} execution is reserved on {previous['device_id']}; no automatic takeover")
    # Existing work must be drained before opening a new process reservation.
    if con.execute("select 1 from handoff_jobs where target_role=? and status in ('in_progress','cancel_requested')", (role,)).fetchone() or con.execute("select 1 from change_requests where reviewer_role=? and status='submitted' and review_claimed_by is not null", (role,)).fetchone():
        raise SystemExit(f"ERROR: role {role} already owns active workflow work; reconcile it before execution acquire")
    generation = int(previous['generation']) + 1 if previous else 1
    token = str(uuid.uuid4())
    con.execute("""insert into role_executions(role_id,generation,token,device_id,session_id,process_id,acquired_at)
        values (?,?,?,?,?,?,?) on conflict(role_id) do update set
        generation=excluded.generation,token=excluded.token,device_id=excluded.device_id,
        session_id=excluded.session_id,process_id=excluded.process_id,acquired_at=excluded.acquired_at,released_at=null""",
        (role,generation,token,device.strip(),session.strip(),process.strip(),now()))
    return token, generation


def release(con: sqlite3.Connection, role: str, token: str, stopped_evidence: str) -> None:
    dispatch.require_role_drained(con, role)
    if not stopped_evidence.strip():
        raise SystemExit("ERROR: --stopped-evidence is required; this is an operator assertion, not OS verification")
    row = con.execute("select token from role_executions where role_id=?", (role,)).fetchone()
    if not row or not row['token'] or row['token'] != token:
        raise SystemExit("ERROR: stale or mismatched execution token")
    if con.execute("select 1 from handoff_jobs where target_role=? and status in ('in_progress','cancel_requested')", (role,)).fetchone() or con.execute("select 1 from change_requests where reviewer_role=? and status='submitted' and review_claimed_by is not null", (role,)).fetchone():
        raise SystemExit("ERROR: drain active workflow work before execution release")
    con.execute("update role_executions set token=null,released_at=? where role_id=?", (now(),role))
